from fastapi import BackgroundTasks, background

from server.controllers.image_controller import ImageController
from server.models.DTO.menu_dto import DishRequest,DishResponse, DishesRecord, MenuItemResponce, MenuRequest, MenuResponse, MenusRecord, ReservationChangeMenuEmail
from server.models.error.notfound_error import NotFoundError
from server.repositories.menu_repository import MenuRepository
from server.service.email_service import information_email, send_change_menu_email
from server.service.mapper_service import DishRecord_To_DishResponse, menuRecord_To_MenuResponse, menuRecord_toMenuItemResponce


def same_dish(old:DishesRecord|None,dish:DishRequest)->bool:
    """True when the staff saves a dish as it is, with what the Menus & dishes page sends"""
    return old is not None and (
        old.name,old.description or "",old.ingredients,old.category,old.imageId,float(old.price or 0),old.currency,
        sorted(a.id for a in old.allergenes or [])
    )==(dish.name,dish.description or "",dish.ingredients,dish.category,dish.imageId,dish.price,dish.currency,sorted(dish.allergenes or []))


def changes_the_menu(old:MenusRecord|None,menu:MenuRequest)->bool:
    """True when the guests would read another menu, the same check of the Menus & dishes page:
    a save that only adds or removes times changes nothing for the times that keep the menu"""
    if old is None or menu.modifyDishes:
        return True
    return (old.name!=menu.name or old.isFixed!=menu.isFixed or (old.notes or "")!=(menu.notes or "")
            or (menu.isFixed and float(old.price or 0)!=float(menu.price or 0)))


class MenuController():
    def __init__(self):
        self.repo=MenuRepository()

    async def upsert_dish(self,dish:list[DishRequest],background_tasks:BackgroundTasks)->list[DishResponse]:
        response=[]
        listDishesId=[]
        image_controller = ImageController()
        known=[d.id for d in dish if d.id is not None]
        old={o.id:o for o in await self.repo.get_dishes(known)} if known else {}
        # a dish saved as it is stays where it is: no copy for the past meals and nobody to warn
        changed=[not same_dish(old.get(d.id),d) for d in dish]
        saved=iter(await self.repo.upsert_dish([d for d,c in zip(dish,changed) if c]))

        for d,c in zip(dish,changed):
            r:DishesRecord=next(saved) if c else old[d.id]
            try:
                if r.imageId !=None:
                    image= await image_controller.get_images_info(r.imageId)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            response.append(
                DishRecord_To_DishResponse(r,image)
            )
            if c:
                listDishesId.append(r.id)
        advise= await self.repo.find_reservation_dish(listDishesId)
        for a in advise:
            information_email(send_change_menu_email,a,background_tasks)

        return response

    async def upsert_menu(self,menu:MenuRequest,background_tasks:BackgroundTasks)->list[MenuResponse]:
        dishes=[]
        old=await self.repo.get_menu(menu.menuId) if menu.menuId is not None else None
        result:MenusRecord=await self.repo.upsert_menu(menu)
        image_controller = ImageController()
        for r in result.dishes:
            try:
                if r.imageId !=None:
                    print(f"{r.id}")
                    image=await image_controller.get_images_info(r.imageId)
                else:
                    image=None
            except:
                raise NotFoundError("image not found")
            dishes.append(
                DishRecord_To_DishResponse(r,image)
            )
        added_or_removed={req.id for req in menu.timeSlotId}
        advise:ReservationChangeMenuEmail= await self.repo.find_reservation_menu(result.id,added_or_removed,changes_the_menu(old,menu))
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
        # no dishes yet is an empty list, as for the menus, so the menu page can still load
        result=await self.repo.get_dishes(dishIds)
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
