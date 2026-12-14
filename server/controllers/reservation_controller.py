from typing import Optional

from server.models.enum.user_type import UserType
from server.repositories.reservation_repository import ReservationRepository
from server.models.DTO.reservation_dto import ReservationCreate, ReservationForHikerResponse, ReservationHikerCreate, ReservationInfoResponse, ReservationMailDTO,ReservationResponse,ReservationUpdate, ReservationUpdateStaff, SearchFilter
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.error.notfound_error import NotFoundError
from server.models.error.conflict_error import ConflictError
from server.models.error.forbidden_error import ForbiddenError
from server.models.enum.slot_status import SlotStatus
from server.models.enum.reservation_status import ReservationStatus
from server.service.booking_service import check_time_employee_reservation, special_requirment_equal_DAO_DTO_list, validate_change_staff_deadline, validate_two_hour_rule,assign_tables_for_party,validate_change_deadline
from server.service.mapper_service import UserDetailRes_to_UserCreateDTO, reservationDTO_to_response,reservationEmailDto_to_email, reservationHikerCreate_to_reservationCreate
from server.service.email_service import information_email, send_booking_confirmation_email,send_password_to_user_email
from server.controllers.user_controller import UserController
from server.models.enum.hiker_type import HikerType
from fastapi import BackgroundTasks
from server.models.DTO.user_dto import UserCreateDTO, UserDetailReservationDTO, UserResponseDTO
import asyncio
import secrets

# One booking at a time between the check of the free seats and the save, otherwise two bookings sent
# at the same moment both see the same free seats. Whoever takes or gives back seats (also the change of
# a booking, MH-06) uses this same lock.
# shortcut: it works inside one server process, which is how it runs also in Docker; with more processes
# the lock has to move to the database (a transaction started with BEGIN IMMEDIATE in SQLite)
booking_lock = asyncio.Lock()

def generate_password(length: int = 12) -> str:
    # PO #46: the employee tells it to the hiker, so no symbols and no look-alikes like O and 0, l and 1
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def confirm_by_mail(res,background_tasks:BackgroundTasks|None,changed:bool=False,cancelled:bool=False):
    """Mail of a new, changed or cancelled booking, with its details as they are now (MH-03, MH-06, MH-08, PO issue #41)"""
    # a temporary hiker booked without an email (PO #5) gets no mail
    if res.contact_email is None:
        return
    if res.hiker is None:
        name= res.contact_name
    else:
        name= res.hiker.full_name
    mail:ReservationMailDTO=reservationEmailDto_to_email(
            res.booking_reference,
            res.contact_email,
            res.slot.date.strftime("%d/%m/%Y"),
            f"{res.slot.start_time:%H:%M}-{res.slot.end_time:%H:%M}",
            res.party_size,
            res.requirements,
            name,
            res.contact_name,
            changed,
            cancelled
        )
    information_email(send_booking_confirmation_email,mail,background_tasks)


class ReservationController():
    def __init__(self):
        self.repo=ReservationRepository()

    async def _check_user(self,type:HikerType,user_info:UserDetailReservationDTO)->tuple[int,UserCreateDTO|None]:
        """Create account if needed"""
        userController=UserController()
        if type==HikerType.NEW:
            psw=generate_password()
            newUser=UserDetailRes_to_UserCreateDTO(user_info,psw)
            newUser.first_login=True
            userRes:UserResponseDTO=await userController.create_user(newUser)
            user= (userRes.id, newUser)

        elif type== HikerType.PRESENT:
            # the hiker the employee picked in the search, not a new search on a piece of the email
            found=await userController.get_user(user_info.id)
            if found is None or found.role!=UserType.HIKER:
                raise NotFoundError("hiker not found")
            # the confirmation goes to the email of the account when no other one is given
            user_info.email=found.email
            user=(found.id,None)

        elif type== HikerType.TEMPORARY:
            user=(None,None)

        else:
            raise ConflictError(f"\"{type}\" doesn't exist as type of hiker")
        return user

    async def _check_slot_for_booking(self,two_hours_check:bool,slot_id:int,user_id:Optional[int]=None)->TimeSlotDAO:
        """MH-01 rules of the slot, for a new booking and for a booking moved there (MH-06);
        the booking of the staff skips the 2 hours (two_hours_check False, PO #35)"""
        #check time slot
        timeSlot=await self.repo.get_time_slot(slot_id)
        if timeSlot is None:
            raise NotFoundError("time slot not found")

        #check availability
        if timeSlot.status!=SlotStatus.OPEN:
            raise ConflictError("time slot is not open")

        #check two hour rule
        if two_hours_check:
            validate_two_hour_rule(timeSlot,None)

        # Check rule: Only one booking per time slot on a date per hiker
        if user_id is not None and await self.repo.get_reservation_confirmed(user_id,slot_id) is not None:
            raise ConflictError("Hiker already has a confirmed booking for this time slot.")
        return timeSlot

    async def _own_reservation(self,reference:str,user_id:int,role:UserType):
        """The booking with its tables: a hiker reaches only their own bookings, the hut staff all of them"""
        res,tables= await self.repo.get_reservation_by_reference(reference)
        if not res :
            raise NotFoundError("booking reference not found")
        if res.user_id!=user_id and role==UserType.HIKER:
            raise ForbiddenError("you cannot see other reservation")
        return res,tables

    async def create_reservation(self,reservation:ReservationCreate,background_tasks:BackgroundTasks|None=None)->ReservationResponse:       
        """Creation reservation"""
        # the slot is read inside the lock, so its free seats already count the booking saved just before
        async with booking_lock:

            timeSlot=await self._check_slot_for_booking(True,reservation.slot_id,reservation.user_id)

            # Check available capacity (Capacity Deduction constraint), on the slot just read, as the change does
            remaining = sum(st.free_seats for st in timeSlot.slot_tables if st.is_available)
            if reservation.party_size > remaining:
                raise ConflictError(
                    f"Not enough seats available (requested {reservation.party_size}, remaining {remaining})."
                )
            #allocation
            table_allocations = assign_tables_for_party(timeSlot, reservation.party_size)
            res,tables= await self.repo.transaction_add_reservation(reservation,table_allocations)
        confirm_by_mail(res,background_tasks)
        return reservationDTO_to_response(res,tables)

    async def get_reservation_by_reference(self,reference:str,user_id:int,role:UserType):
        res,tables= await self._own_reservation(reference,user_id,role)
        return reservationDTO_to_response(res,tables)

    async def get_reservation_by_user_id(self,user_id:int):
            res= await self.repo.get_reservation_by_user_id(user_id)
            listRes=[]
            for r,a in res:
                listRes.append(reservationDTO_to_response(r,a))
            return listRes

    async def update_reservation(self,reference:str,user_id:int,changes:ReservationUpdate,background_tasks:BackgroundTasks|None=None)->ReservationResponse:
        """Change of a booking (MH-06): it is treated as a new booking, so the MH-01 rules hold (PO issues #38 and #48)"""
        async with booking_lock:
            current,_= await self._own_reservation(reference,user_id,UserType.HIKER)
            if current.status!=ReservationStatus.CONFIRMED.value:
                raise ConflictError("only confirmed bookings can be changed")
            # PO issue #43: until 48 hours before the old slot, and before the new one too
            validate_change_deadline(current.slot)
            if changes.slot_id!=current.slot_id:
                validate_change_deadline(await self._check_slot_for_booking(True,changes.slot_id,user_id))
            elif current.slot.status!=SlotStatus.OPEN:
                raise ConflictError("time slot is not open")
            await self.repo.transaction_update_reservation(current.id,changes.slot_id,changes.party_size,changes.special_requirements)

        # read again, so the answer and the email show the booking as it is now
        res,tables= await self.repo.get_reservation_by_reference(reference)
        confirm_by_mail(res,background_tasks,changed=True)
        return reservationDTO_to_response(res,tables)

    async def update_reservation_staff(self,reference:str,changes:ReservationUpdateStaff,background_tasks:BackgroundTasks)->ReservationInfoResponse:
         async with booking_lock:
            current,_= await self.repo.get_reservation_by_reference(reference)
            
            if not current:
                raise NotFoundError(f"not found reservation with referece: {reference}")
            if current.status!=ReservationStatus.CONFIRMED.value:
                raise ConflictError("only confirmed bookings can be changed")
            validate_change_staff_deadline(current.slot)
            
            if changes.slot_id!=current.slot_id:
                validate_change_staff_deadline(await self._check_slot_for_booking(False,changes.slot_id,current.user_id))
            elif current.slot.status!=SlotStatus.OPEN:
                raise ConflictError("time slot is not open")
    
            #controll on table setting
            if changes.table_set:
                if changes.party_size!= sum(table.assigned_seats for table in changes.table_set):
                    raise ConflictError("you forgot to assaing some person at the table")
                
            await self.repo.transaction_update_reservation_staff(current.id,changes.slot_id,changes.party_size,changes.special_requirements,changes.table_set)
            # read again, so the answer and the email show the booking as it is now
            res,tables= await self.repo.get_reservation_by_reference(reference)
            if (not special_requirment_equal_DAO_DTO_list( current.requirements, changes.special_requirements)
                or changes.party_size != current.party_size
                or changes.slot_id != current.slot_id
            ):
                """not advise if table is only change"""
                confirm_by_mail(res,background_tasks,changed=True)
            return (await self.repo.searchReservation(SearchFilter(bookingReference=reference)))[0]
         
    async def delete_reservation(self,reference:str,user_id:int,background_tasks:BackgroundTasks|None=None)->None:
        """Cancel a reservation, release its seats, and notify the hiker by email (MH-08)."""
        async with booking_lock:
            res,_= await self.repo.get_reservation_by_reference(reference)
            if not res:
                raise NotFoundError("booking reference not found")
            if res.user_id != user_id:
                raise ForbiddenError("you cannot cancel another hiker's reservation")
            if res.status!=ReservationStatus.CONFIRMED.value:
                raise ConflictError("only confirmed bookings can be cancelled")
            # PO #8 "at any time" is until the meal: once the slot has started nothing changes (PO #60), the same check as the staff booking
            if not check_time_employee_reservation(res.slot):
                raise ConflictError("The meal has already started, so the booking can no longer be cancelled.")
            await self.repo.transaction_cancel_reservation(res.id)
        confirm_by_mail(res,background_tasks,cancelled=True)

    async def create_reservation_for_hiker(self,reservation:ReservationHikerCreate,background_tasks:BackgroundTasks|None=None):
        """A booking made by the staff for a new, existing or temporary hiker (MH-07)"""
        async with booking_lock:
            user_create=False
            try:
                user_id,user=await self._check_user(reservation.hiker_type,reservation.user_info)        
                user_create=reservation.hiker_type==HikerType.NEW
                timeSlot=await self._check_slot_for_booking(False,reservation.slot_id,user_id)
                
                #check hours of reservation
                if not check_time_employee_reservation(timeSlot):
                     raise ConflictError("the time slot has already started")
                
                # Check available capacity (Capacity Deduction constraint), on the slot just read, as the change does
                remaining = sum(st.free_seats for st in timeSlot.slot_tables if st.is_available)
                if reservation.party_size > remaining:
                    raise ConflictError(
                        f"Not enough seats available (requested {reservation.party_size}, remaining {remaining})."
                    )
                
                #allocation
                table_allocations = assign_tables_for_party(timeSlot, reservation.party_size)
                new_res=reservationHikerCreate_to_reservationCreate(reservation,user_id)
                res,tables= await self.repo.transaction_add_reservation(new_res,table_allocations)
            except Exception as e:
                if reservation.hiker_type==HikerType.NEW and user_create:
                    usercontroller=UserController()
                    await usercontroller.delete_user(user_id)
                raise(e)
        
        response=ReservationForHikerResponse(**reservationDTO_to_response(res,tables).model_dump())
        if reservation.hiker_type==HikerType.NEW:
            information_email(send_password_to_user_email,user,background_tasks)
            # PO #46: sent by email and also shown to the employee, who can tell it to the hiker
            response.generated_password=user.password
        confirm_by_mail(res,background_tasks)

        return response
    
    async def searchReservation(self,filter:SearchFilter)->list[ReservationInfoResponse]:
        return await self.repo.searchReservation(filter)