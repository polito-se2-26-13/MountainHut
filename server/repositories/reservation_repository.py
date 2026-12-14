from server.database import AsyncSessionLocal
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Tuple
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.sqlite import insert
from server.models.DAO.user import UserDAO
from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import SlotTableDAO, TimeSlotDAO
from server.models.DAO.reservation import ReservationDAO, ReservationTableAssignmentDAO
from server.models.DTO.reservation_dto import AssignedTableInfo, AssignedTableInfoStaff, ReservationCreate, ReservationInfoResponse, SearchFilter, SpecialRequirementDTO, SpecialRequirementDTOStaff
from server.models.enum.reservation_status import ReservationStatus
from server.models.enum.slot_status import SlotStatus
from server.models.enum.user_type import UserType
from server.models.error.notfound_error import NotFoundError
from server.models.error.conflict_error import ConflictError
from server.service.booking_service import assign_tables_for_party, manual_assign_tables_for_party
from datetime import date, time

from server.service.mapper_service import reservationTableAssignmentDAO_to_AssignedTableInfo,specialRequirementDTO_to_DAO

class ReservationRepository:

    def __init__(self, session: Optional[AsyncSession] = None):
        self._session = session

    async def _get_session(self) -> AsyncSession:
        return self._session or AsyncSessionLocal()
    
    async def get_time_slot(self,timeSlot_id:int)->TimeSlotDAO|None:
        async with await self._get_session() as session:
            result = await session.execute(
                select(TimeSlotDAO).where(TimeSlotDAO.id == timeSlot_id))
            return result.scalar_one_or_none()
    
    async def get_reservation_confirmed(self,user_id:int,slot_id:int)->ReservationDAO|None:
        async with await self._get_session() as session:
            res=await session.execute(
            select(ReservationDAO)
            .join(UserDAO, ReservationDAO.user_id == UserDAO.id)
            .where(
                ReservationDAO.user_id == user_id,
                ReservationDAO.slot_id == slot_id,
                ReservationDAO.status == ReservationStatus.CONFIRMED.value,
                UserDAO.role == UserType.HIKER.value
            ))
            return res.scalar_one_or_none()
    
    async def get_slot_availability(self, slot_id: int, party_size: Optional[int] = None) -> dict:
        """Free seats of a slot and, for a party size, the tables a booking would get (MH-04)."""
        slot = await self.get_time_slot(slot_id)
        if not slot:
            raise NotFoundError(f"Time slot with id {slot_id} not found.")

        # occupied_seats and free_seats of the model count only confirmed bookings, as the booking does
        tables = sorted((st for st in slot.slot_tables if st.is_available), key=lambda st: st.table.table_number)
        total_capacity = sum(st.available_seats for st in tables)
        reserved_seats = sum(st.occupied_seats for st in tables)
        remaining_seats = max(0, total_capacity - reserved_seats)
        is_open = slot.status == SlotStatus.OPEN.value

        layout = None
        if party_size is not None:
            layout = []
            if is_open:
                try:
                    # the same choice the booking makes, so the preview is what the hiker will get
                    layout = [
                        {"table_number": st.table.table_number, "assigned_seats": seats, "location": st.table.location}
                        for st, seats in assign_tables_for_party(slot, party_size)
                    ]
                except ConflictError:
                    pass
        is_available = is_open and (len(layout) > 0 if party_size is not None else remaining_seats > 0)

        layout_summary = None
        if len(layout or []) == 1:
            layout_summary = f"{party_size} seat(s) at Table {layout[0]['table_number']}"
        elif layout:
            # e.g. "2 + 3 + 1 seats", as in the MH-04 clarification
            layout_summary = f"{' + '.join(str(t['assigned_seats']) for t in layout)} seats"

        return {
            "slot_id": slot.id,
            "date": slot.date.isoformat(),
            "start_time": slot.start_time.strftime("%H:%M"),
            "end_time": slot.end_time.strftime("%H:%M"),
            "meal_type": slot.meal_type,
            "status": slot.status,
            "total_capacity": total_capacity,
            "reserved_seats": reserved_seats,
            "remaining_seats": remaining_seats,
            "is_available": is_available,
            "party_size": party_size,
            "layout_summary": layout_summary,
            "layout": layout,
            "tables": [
                {
                    "table_number": st.table.table_number,
                    "capacity": st.available_seats,
                    "occupied_seats": st.occupied_seats,
                    "free_seats": st.free_seats,
                    "location": st.table.location,
                }
                for st in tables
            ],
        }

    async def get_slot_availability_by_date_time(
        self, slot_date: date, slot_time: Optional[time]= None, party_size: Optional[int]= None
    ) -> list[dict]:
        """The slots of a date with their availability (MH-04): with a time only the slot running at that time,
        without it every slot of the day in time order, so the page can offer them to choose from"""
        async with await self._get_session() as session:
            query=select(TimeSlotDAO).where(TimeSlotDAO.date == slot_date).order_by(func.time(TimeSlotDAO.start_time))
            if slot_time is not None:
                query=query.where(TimeSlotDAO.start_time <= slot_time, TimeSlotDAO.end_time > slot_time)
            slots = (await session.execute(query)).scalars().all()
        # is_available says if the party fits, so a full slot is still listed and the page decides what to show
        return [await self.get_slot_availability(s.id, party_size) for s in slots]

    def _occupancy_from_availability(self, availability: dict) -> dict:
        """Return only the employee occupancy fields, not the party-layout preview."""
        return {
            key: availability[key]
            for key in (
                "slot_id",
                "date",
                "start_time",
                "end_time",
                "meal_type",
                "status",
                "total_capacity",
                "reserved_seats",
                "remaining_seats",
                "tables",
            )
        }

    async def get_slot_occupancy(self, slot_id: int) -> dict:
        availability = await self.get_slot_availability(slot_id)
        return self._occupancy_from_availability(availability)

    async def get_slots_occupancy(self, slot_date: Optional[date] = None) -> list[dict]:
        async with await self._get_session() as session:
            query = select(TimeSlotDAO).order_by(TimeSlotDAO.date, func.time(TimeSlotDAO.start_time))
            if slot_date is not None:
                query = query.where(TimeSlotDAO.date == slot_date)
            slots = (await session.execute(query)).scalars().all()
        return [await self.get_slot_occupancy(slot.id) for slot in slots]


    async def _give_place_of_cancelled(self, session: AsyncSession, user_id: int | None, slot_id: int) -> None:
        """uq_user_slot_reservation allows one booking per hiker and slot, and a cancelled booking stays in the history:
        when the hiker books that slot again, the cancelled one gives its place to the new one."""
        if user_id is None:
            return
        cancelled = await session.execute(select(ReservationDAO).where(
            ReservationDAO.user_id == user_id,
            ReservationDAO.slot_id == slot_id,
            ReservationDAO.status == ReservationStatus.CANCELLED.value,
        ))
        for old in cancelled.scalars().all():
            await session.delete(old)
        await session.flush()

    async def transaction_add_reservation(self,
        reservation:ReservationCreate,table_allocations:List[Tuple[SlotTableDAO, int]])->Tuple[ReservationDAO,List[AssignedTableInfo]]:
        async with await self._get_session() as session:
            await self._give_place_of_cancelled(session, reservation.user_id, reservation.slot_id)
            res = ReservationDAO(
                    user_id=reservation.user_id,
                    slot_id=reservation.slot_id,
                    party_size=reservation.party_size,
                    requirements=specialRequirementDTO_to_DAO(reservation.special_requirements),
                    contact_name=reservation.contact_name,
                    contact_email=reservation.contact_email,
                    contact_phone=reservation.contact_phone,
                    status=ReservationStatus.CONFIRMED.value,
                )
            session.add(res)
            await session.flush()
            assignments:List[AssignedTableInfo]=[]
            for slot_table, seats in table_allocations:
                    assignment = ReservationTableAssignmentDAO(
                        reservation_id=res.id,
                        slot_table_id=slot_table.id,
                        assigned_seats=seats,
                    )
                    session.add(assignment)
                    assignments.append(reservationTableAssignmentDAO_to_AssignedTableInfo(assignment,slot_table.table.table_number))
            
            try:
                await session.commit()
                await session.refresh(res)
            except:
                await session.rollback()
                raise ValueError(f"Failed to create reservation due to database constraint")
        return [res,assignments]

    async def transaction_update_reservation(self, reservation_id: int, slot_id: int, party_size: int,
                                             requirements: List[SpecialRequirementDTO]) -> None:
        """Gives the booking's seats back and assigns its tables again, all in one commit (MH-06)."""
        async with await self._get_session() as session:
            reservation = await session.get(ReservationDAO, reservation_id)
            if slot_id != reservation.slot_id:
                await self._give_place_of_cancelled(session, reservation.user_id, slot_id)
            # the booking gives its seats back: the slot stops counting them, and delete-orphan deletes them at the flush
            reservation.table_assignments.clear()
            await session.flush()
            # load the slot again with all its bookings: after the flush they would be read one by one,
            # which async SQLAlchemy cannot do (MissingGreenlet when other bookings share the slot)
            slot = await session.get(TimeSlotDAO, slot_id, populate_existing=True)
            # a ConflictError here closes the session without commit, so the booking stays as it was (PO issue #38)
            remaining = sum(st.free_seats for st in slot.slot_tables if st.is_available)
            if party_size > remaining:
                # the same check and message as a new booking
                raise ConflictError(f"Not enough seats available (requested {party_size}, remaining {remaining}).")
            allocations = assign_tables_for_party(slot, party_size)
            reservation.slot_id = slot_id
            reservation.party_size = party_size
            reservation.requirements = specialRequirementDTO_to_DAO(requirements)
            for slot_table, seats in allocations:
                session.add(ReservationTableAssignmentDAO(
                    reservation_id=reservation_id, slot_table_id=slot_table.id, assigned_seats=seats))
            await session.commit()
    
    async def transaction_update_reservation_staff(self, reservation_id: int, slot_id: int, party_size: int,
                                             requirements: List[SpecialRequirementDTOStaff],list_tables:list[AssignedTableInfoStaff]) -> None:
        async with await self._get_session() as session:
            reservation = await session.get(ReservationDAO, reservation_id)
            if slot_id != reservation.slot_id:
                await self._give_place_of_cancelled(session, reservation.user_id, slot_id)
            # the booking gives its seats back: the slot stops counting them, and delete-orphan deletes them at the flush
            reservation.table_assignments.clear()
            await session.flush()
            # load the slot again with all its bookings: after the flush they would be read one by one,
            # which async SQLAlchemy cannot do (MissingGreenlet when other bookings share the slot)
            slot = await session.get(TimeSlotDAO, slot_id, populate_existing=True)
            # a ConflictError here closes the session without commit, so the booking stays as it was (PO issue #38)
            remaining = sum(st.free_seats for st in slot.slot_tables if st.is_available)
            if party_size > remaining:
                # the same check and message as a new booking
                raise ConflictError(f"Not enough seats available (requested {party_size}, remaining {remaining}).")
            
            #manual allocation
            if list_tables:
                allocations=manual_assign_tables_for_party(slot,party_size,list_tables)
            else:
                allocations = assign_tables_for_party(slot, party_size)

            reservation.slot_id = slot_id
            reservation.party_size = party_size
            reservation.requirements = specialRequirementDTO_to_DAO(requirements)
            for slot_table, seats in allocations:
                session.add(ReservationTableAssignmentDAO(
                    reservation_id=reservation_id, slot_table_id=slot_table.id, assigned_seats=seats))
            
            await session.commit()
    
    async def transaction_cancel_reservation(self, reservation_id: int) -> None:
        """Cancels a reservation (MH-08). The booking stays, so the hiker still sees it in the history.
        It keeps its tables, which the lookups by reference and by hiker join, but its seats are free again:
        occupied_seats counts only the confirmed bookings."""
        async with await self._get_session() as session:
            reservation = await session.get(ReservationDAO, reservation_id)
            reservation.status = ReservationStatus.CANCELLED.value
            await session.commit()

    async def get_reservation_by_reference(self,reference:str)->tuple[ReservationDAO,list[AssignedTableInfo]]:
        async with await self._get_session() as session:
            result =await session.execute(select(
                ReservationDAO,
                ReservationTableAssignmentDAO.slot_table_id,
                ReservationTableAssignmentDAO.assigned_seats,
                TableDAO.table_number)
                    .where(ReservationTableAssignmentDAO.reservation_id==ReservationDAO.id,
                           SlotTableDAO.id==ReservationTableAssignmentDAO.slot_table_id,
                           TableDAO.id==SlotTableDAO.table_id,
                           ReservationDAO.booking_reference==reference))
        rows = result.all()
        if not rows:
            return None,[]
        
        res = rows[0][0]
        assignments:List[AssignedTableInfo]=[]
        for reservation, slot_table_id, assigned_seats , table_number in rows:
            info=AssignedTableInfo(
                table_id=slot_table_id,
                table_number=table_number,
                assigned_seats=assigned_seats
            )
            assignments.append(info)
        return res, assignments

    async def get_reservation_by_user_id(self,user_id:int)->list[tuple[ReservationDAO,list[AssignedTableInfo]]]:
            async with await self._get_session() as session:
                result =await session.execute(select(
                    ReservationDAO,
                    ReservationTableAssignmentDAO.slot_table_id,
                    ReservationTableAssignmentDAO.assigned_seats,
                    TableDAO.table_number)
                        .where(ReservationTableAssignmentDAO.reservation_id == ReservationDAO.id,
                                SlotTableDAO.id == ReservationTableAssignmentDAO.slot_table_id,
                                TableDAO.id == SlotTableDAO.table_id,
                                ReservationDAO.user_id == user_id))
            rows = result.all()
            if not rows:
                return []
            
            reservations = {}

            for res, slot_table_id, assigned_seats, table_number in rows:
                if res.id not in reservations:
                    reservations[res.id] = (res, [])

                reservations[res.id][1].append(
                    AssignedTableInfo(
                        table_id=slot_table_id,
                        table_number=table_number,
                        assigned_seats=assigned_seats
                    )
                )

            return list(reservations.values())

    async def searchReservation(self,filter:SearchFilter)->list[ReservationInfoResponse]:
        async with await self._get_session() as session:
            query=select(ReservationDAO)
            
            if filter.bookingReference:
                query=query.where(ReservationDAO.booking_reference.ilike(f"{filter.bookingReference}"))
            
            if filter.dateMin or filter.dateMax or filter.mealType:
                query=query.where(ReservationDAO.slot_id==TimeSlotDAO.id)
            if filter.dateMin:
                query=query.where( or_(
                        TimeSlotDAO.date > filter.dateMin.date(),
                        and_(
                            TimeSlotDAO.date == filter.dateMin.date(),
                            TimeSlotDAO.start_time >= filter.dateMin.time()
                        )))
            if filter.dateMax:
                query=query.where( or_(
                        TimeSlotDAO.date < filter.dateMax.date(),
                        and_(
                            TimeSlotDAO.date == filter.dateMax.date(),
                            TimeSlotDAO.end_time <= filter.dateMax.time()
                        )))

            if filter.mealType:
                query=query.where(TimeSlotDAO.meal_type==filter.mealType)

            if filter.partySizeMin:
                query=query.where(ReservationDAO.party_size>=filter.partySizeMin)
            if filter.partySizeMax:
                query=query.where(ReservationDAO.party_size<=filter.partySizeMax)

            if filter.contactName:
                query=query.where(ReservationDAO.contact_name.ilike(f"{filter.contactName}"))
            
            if filter.contactMail:
                query=query.where(ReservationDAO.contact_email.ilike(f"{filter.contactMail}"))
            
            if filter.contactNumber:
                query=query.where(ReservationDAO.contact_phone.ilike(f"{filter.contactNumber}"))

            result=await session.execute(query)

            response=[]
            for r in result.scalars().all():
                response.append(r.to_ReservationInfoResponse())
            return response
