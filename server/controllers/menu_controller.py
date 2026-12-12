from fastapi import BackgroundTasks, background

from server.controllers.image_controller import ImageController
from server.models.DTO.menu_dto import DishRequest,DishResponse, DishesRecord, MenuItemResponce, MenuRequest, MenuResponse, MenusRecord, ReservationChangeMenuEmail
from server.models.error.notfound_error import NotFoundError
from server.repositories.menu_repository import MenuRepository
from server.service.email_service import information_email, send_change_menu_email
from server.service.mapper_service import DishRecord_To_DishResponse, menuRecord_To_MenuResponse, menuRecord_toMenuItemResponce


class MenuController():
    def __init__(self):
        self.repo=MenuRepository()

    async def upsert_dish(self,dish:list[DishRequest],background_tasks:BackgroundTasks)->list[DishResponse]:
        response=[]
        listDishesId=[]
        image_controller = ImageController()
        result:list[DishesRecord]=await self.repo.upsert_dish(dish)

        for r in result:
            try:
                if r.imageId !=None:
                    print("IMAGE ID DAL DATABASE:", r.imageId)
                    image= await image_controller.get_images_info(r.imageId)
                    print("IMAGE RECUPERATA:", image)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            response.append(
                DishRecord_To_DishResponse(r,image)
            )
            listDishesId.append(r.id)
        advise= await self.repo.find_time_slot_dish(listDishesId)
        for a in advise:
            information_email(send_change_menu_email,a,background_tasks)

        for i, dish in enumerate(response):
            print(i, type(dish), dish)
        return response

    async def upsert_menu(self,menu:MenuRequest,background_tasks:BackgroundTasks)->list[MenuResponse]:
        dishes=[]
        result:MenusRecord=await self.repo.upsert_menu(menu)
        image_controller = ImageController()
        for r in result.dishes:
            try:
                if r.imageId !=None:
                    image=await image_controller.get_images_info(r.imageId)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            dishes.append(
                DishRecord_To_DishResponse(r,image)
            )
        advise:ReservationChangeMenuEmail= await self.repo.find_time_slot_menu(result.id)
        for a in advise:
            information_email(send_change_menu_email,a,background_tasks)
        response=menuRecord_To_MenuResponse(result,dishes)
        return response

    async def get_menu_list(self)->list[MenuItemResponce]:
        result=await self.repo.get_menu_list()
        response=[]
        for r in result:
            response.append(menuRecord_toMenuItemResponce(r))
        return response


    async def get_menu(self,menuId:int)->MenuResponse:
        dishes=[]
        image_controller = ImageController()
        result=await self.repo.get_menu(menuId)
        if not result:
            raise NotFoundError("menu not found")
        for r in result.dishes:
            try:
                if r.imageId !=None:
                    image=await image_controller.get_images_info(r.imageId)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            
            dishes.append(
                DishRecord_To_DishResponse(r,image)
            )
        response=menuRecord_To_MenuResponse(result,dishes)
        return response

    async def get_dishes(self,dishIds:list[int]|None)->list[DishResponse]:
        response=[]
        image_controller = ImageController()
        result=await self.repo.get_dishes(dishIds)
        if not result:
            raise NotFoundError("any dishes found")
        for r in result:
            try:
                if r.imageId !=None:
                    image=await image_controller.get_images_info(r.imageId)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            response.append(
                DishRecord_To_DishResponse(r,image)
            )
        return response
    
    async def get_allergenes(self):
        result=await self.repo.get_allergenes()
        if result is None:
            raise NotFoundError("any allergenes saved")
        return result
