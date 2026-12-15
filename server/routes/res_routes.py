from server.models.DTO.reservation_dto import ReservationForHikerResponse, ReservationHikerCreate, ReservationInfoResponse, ReservationResponse,ReservationCreate,ReservationUpdate, ReservationUpdateStaff, SearchFilter
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from server.config.config import ROUTES
from server.middleware.auth_middleware import authenticate_user
from server.models.enum.user_type import UserType
from server.controllers.reservation_controller import ReservationController

router=APIRouter(prefix=ROUTES['RESERVATION'],tags=["Reservation"])
controller=ReservationController()

@router.post("", 
             response_model=ReservationResponse, 
             status_code=status.HTTP_201_CREATED,
             )
async def create_reservation(reservation:ReservationCreate,background_tasks:BackgroundTasks,user=Depends(authenticate_user([UserType.HIKER]))):
     # from the token and not from the body, otherwise anyone could book in someone else's name
     reservation.user_id=user.id
     # the confirmation goes to the account when the hiker does not choose another address (MH-03)
     reservation.contact_email=reservation.contact_email or user.email
     return await controller.create_reservation(reservation,background_tasks)

@router.post("/search",
            response_model=list[ReservationInfoResponse],
            status_code=status.HTTP_200_OK,
            dependencies=[Depends(authenticate_user([UserType.EMPLOYEE, UserType.WARDEN]))]
            )
async def search_reservations(filter:SearchFilter)->list[ReservationInfoResponse]:
     return await controller.searchReservation(filter)

@router.post("/for-hiker",
             response_model=ReservationForHikerResponse,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(authenticate_user([UserType.EMPLOYEE, UserType.WARDEN]))]
             )
async def create_reservation_for_hiker(reservation:ReservationHikerCreate,background_tasks:BackgroundTasks):
     return await controller.create_reservation_for_hiker(reservation,background_tasks)

@router.get("/reference/{reference}",
            response_model=ReservationResponse,
            status_code=status.HTTP_200_OK)
async def get_reservation_by_reference(reference:str,user=Depends(authenticate_user([UserType.HIKER,UserType.EMPLOYEE,UserType.WARDEN]))):
     reservation=await controller.get_reservation_by_reference(reference,user.id,user.role)
     # a hiker reads only their own bookings, the hut staff reads all of them
     return reservation

@router.get("/user",
            response_model=list[ReservationResponse],
            status_code=status.HTTP_200_OK)
async def get_reservation_by_user_id(user=Depends(authenticate_user([UserType.HIKER]))):
     return await controller.get_reservation_by_user_id(user.id)

@router.put("/reference/{reference}/change",
            response_model=ReservationResponse,
            status_code=status.HTTP_200_OK)
async def update_reservation(reference:str,changes:ReservationUpdate,background_tasks:BackgroundTasks,user=Depends(authenticate_user([UserType.HIKER]))):
     return await controller.update_reservation(reference,user.id,changes,background_tasks)

@router.put("/reference/{reference}/staff-change",
            response_model=ReservationInfoResponse,
            status_code=status.HTTP_200_OK,
            dependencies=[Depends(authenticate_user([UserType.EMPLOYEE, UserType.WARDEN]))]
            )
async def update_reservation_staff(reference:str,changes:ReservationUpdateStaff,background_tasks:BackgroundTasks):
     return await controller.update_reservation_staff(reference,changes,background_tasks)

@router.delete("/reference/{reference}",
               status_code=status.HTTP_204_NO_CONTENT)
async def delete_reservation(reference:str,background_tasks:BackgroundTasks,user=Depends(authenticate_user([UserType.HIKER]))):
     await controller.delete_reservation(reference,user.id,background_tasks)

