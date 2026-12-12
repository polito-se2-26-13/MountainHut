from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, UploadFile,status
from fastapi.responses import FileResponse

from server.config.config import ROUTES
from server.controllers.menu_controller import MenuController
from server.middleware.auth_middleware import authenticate_user
from server.models.DTO.menu_dto import AllergenesRecord, DishResponse, DishRequest, MenuItemResponce, MenuRequest, MenuResponse
from server.models.enum.user_type import UserType

router= APIRouter(prefix=ROUTES['MENU'], tags=["MENU"])
controller=MenuController()


@router.get("/allergenes",
            response_model=list[AllergenesRecord],
            status_code=status.HTTP_200_OK,
            #dependencies=[Depends(authenticate_user([UserType.HIKER,UserType.EMPLOYEE,UserType.WARDEN]))]
            )
async def get_allergenes():
    return await controller.get_allergenes()

@router.post("/dishes",
            response_model=list[DishResponse],
            status_code=status.HTTP_201_CREATED,
            #dependencies=[Depends(authenticate_user([UserType.EMPLOYEE,UserType.WARDEN]))]
            )
async def upset_dishes(dishes:list[DishRequest],background_tasks:BackgroundTasks):
    return await controller.upsert_dish(dishes,background_tasks)

@router.post("/dishes/search",
            response_model=list[DishResponse],
            status_code=status.HTTP_200_OK,
            #dependencies=[Depends(authenticate_user([UserType.HIKER,UserType.EMPLOYEE,UserType.WARDEN]))]
            )
async def get_dishes(dishes: list[int] = Body(...)):
    return await controller.get_dishes(dishes)

@router.post("",
            response_model=MenuResponse,
            status_code=status.HTTP_201_CREATED,
           # dependencies=[Depends(authenticate_user([UserType.EMPLOYEE,UserType.WARDEN]))]
            )
async def upset_menu(menu:MenuRequest,background_tasks:BackgroundTasks):
    return await controller.upsert_menu(menu,background_tasks)


@router.get(
    "",
    response_model=list[MenuItemResponce]
)
async def get_menu_list():
    return await controller.get_menu_list()

@router.get(
    "/{menu_id}",
    response_model=MenuResponse
)
async def get_menu(menu_id: int):
    return await controller.get_menu(menu_id)