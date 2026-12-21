from datetime import datetime
import sqlite3
from typing import Optional
from zoneinfo import ZoneInfo
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.sqlite import insert
from server.database import AsyncSessionLocal
from server.models.DAO.menu import AllergenesDAO, DishesDAO, DishAllergenDAO, MenuDishDAO, MenusDAO
from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.DTO.menu_dto import AllergenesRecord, DishRequest, DishesRecord, MenuRequest, MenusRecord, ReservationChangeMenuEmail, ReservationForAdvise
from server.models.DTO.slot_dto import SlotForMenu
from server.models.enum.action_menu import DishAction, MenuTimeSlotAction
from server.models.enum.reservation_status import ReservationStatus
from server.models.enum.slot_status import SlotStatus
from sqlalchemy.exc import IntegrityError

from server.models.error.conflict_error import ConflictError
from server.models.error.notfound_error import NotFoundError
from server.service.booking_service import check_time_employee_changeMenu

class MenuRepository:
    def __init__(self, session: Optional[AsyncSession] = None):
        self._session = session

    async def _get_session(self) -> AsyncSession:
        return self._session or AsyncSessionLocal()

    async def upsert_dish(self,dishes:list[DishRequest])->list[DishesRecord]:
        async with await self._get_session() as session:
            async with session.begin():
                dishRes=[]
                for d in dishes:
                    if d.id is None:
                        dish=await self.insert_dish(session,d)
                    else:
                        dish= await self.update_dish(session,d)
                    dishRes.append(dish)

                return dishRes
    
    @staticmethod
    async def insert_dish(session:AsyncSession,dish:DishRequest)->DishesRecord:
        try:
            result=await session.execute(insert(DishesDAO).values(
                {
                    "name": dish.name,
                    "description": dish.description,
                    "ingredients": dish.ingredients,
                    "category": dish.category,
                    "price": f"{dish.price:.2f}",
                    "currency": dish.currency,
                    "image_id": dish.imageId
                }
            ).returning(DishesDAO))
        except:
            raise NotFoundError("image not uploaded yet")
        newDish=result.scalar().to_domain()
        try:
            for a in dish.allergenes:
                await session.execute(insert(DishAllergenDAO)
                .values(dish_id=newDish.id,allergen_id=a))
        except:
            raise NotFoundError(f"allergen(es) not found in dish {newDish.id}")
        return newDish
    async def update_dish(self,session:AsyncSession,dish:DishRequest)->DishesRecord:
        past=False
        future=False
        menuFuture=set()
        menuPast=set()
        menuToDuplicate=set()
        menuChange=set()
        result=await session.execute(select(TimeSlotDAO,MenuDishDAO.menu_id).where(
            MenuDishDAO.dish_id==dish.id,
            or_(MenuDishDAO.menu_id==TimeSlotDAO.menu_carte, 
                MenuDishDAO.menu_id==TimeSlotDAO.menu_set)
        ))
        #where is the menu?
        for r, menu_id in result.all():
            check = check_time_employee_changeMenu(r)

            print("menu_id:", menu_id)
            print("check:", check)
            print("tipo check:", type(check))

            if check:
                future = True
                menuFuture.add(menu_id)
            else:
                past = True
                menuPast.add(menu_id)

            print("menuFuture:", menuFuture)
            print("menuPast:", menuPast)

        if past==False:
            "only in the future"
            try:
                result=await session.execute(update(DishesDAO).values(
                    {
                        "name": dish.name,
                        "description": dish.description,
                        "ingredients": dish.ingredients,
                        "category": dish.category,
                        "price": f"{dish.price:.2f}",
                        "currency": dish.currency,
                        "image_id": dish.imageId
                    }
                ).where(DishesDAO.id==dish.id).returning(DishesDAO))
                upDish= result.scalar().to_domain()
            except:
               raise NotFoundError("dish not found")
        else:
            menuToDuplicate=menuPast
            menuChange=menuFuture.difference(menuToDuplicate)
            print(menuChange)
            print(menuFuture)
            print(menuToDuplicate)
            print(menuFuture)
            await session.execute(update(DishesDAO).values({"show": False})
            .where(DishesDAO.id==dish.id).returning(DishesDAO))
            
            upDish=await self.insert_dish(session,dish)
            if menuToDuplicate:
                menus:MenusDAO=await session.execute(select(MenusDAO).where(MenusDAO.id.in_(menuToDuplicate)))
                for m in menus.scalars().all():
                    menu:MenusRecord=await self.clone_menu(session,m)
                    menuChange.add(menu.id)
                        
            if menuChange: 
                await session.execute(update(MenuDishDAO).values({"dish_id":upDish.id})
                .where(MenuDishDAO.dish_id == dish.id,MenuDishDAO.menu_id.in_(menuChange)))    
        #update allergenes
        await session.execute(delete(DishAllergenDAO).where(DishAllergenDAO.dish_id==upDish.id))        
        for a in dish.allergenes:
            try:
                await session.execute(insert(DishAllergenDAO).values(dish_id=upDish.id,allergen_id=a))
            except:
                raise NotFoundError(f"allergen not found in dish {dish.name}")
            allergen=await session.execute(select(AllergenesDAO).where(AllergenesDAO.id==a))
            upDish.allergenes.append(allergen.scalar_one().to_domain())

        return upDish

    @staticmethod
    async def clone_menu(session:AsyncSession,menu:MenusDAO,slotIds:set[int]|None=None)->MenusRecord:
        #clone menu, the copy takes the future time slots in slotIds (all of them if None)
        oldId=menu.id
        try:
            result=await session.execute(insert(MenusDAO).values({
                "name": menu.name,
                "is_fixed": menu.is_fixed,
                "notes": menu.notes,
                "price": menu.price,
                "currency": menu.currency
            }).returning(MenusDAO))
            newMenu=result.scalar().to_domain()
        except:
            raise NotFoundError("Menu not found")
        #clone dish references
        dish_refereceses=await session.execute(select(MenuDishDAO.dish_id).where(MenuDishDAO.menu_id==oldId).distinct())
        for ref in dish_refereceses.scalars().all():
            await session.execute(insert(MenuDishDAO)
            .values(menu_id=newMenu.id,dish_id=ref))

        #clone menu in the future
        time_slots=await session.execute(select(TimeSlotDAO)
            .where(or_(TimeSlotDAO.menu_set==oldId,TimeSlotDAO.menu_carte==oldId)))
        keepsFuture=False
        for ts in time_slots.scalars().all():
            if check_time_employee_changeMenu(ts):
                #true is in the future
                if slotIds is not None and ts.id not in slotIds:
                    #this time slot keeps the old menu
                    keepsFuture=True
                elif newMenu.isFixed:
                    await session.execute(update(TimeSlotDAO).values(menu_set=newMenu.id)
                    .where(TimeSlotDAO.id==ts.id))
                else:
                    await session.execute(update(TimeSlotDAO).values(menu_carte=newMenu.id)
                    .where(TimeSlotDAO.id==ts.id))
        #the old menu stays in the list while a future time slot still uses it
        if not keepsFuture:
            await session.execute(update(MenusDAO).values(show=False)
            .where(MenusDAO.id==oldId))
        return newMenu


    @staticmethod
    def compact_info_for_email(result)->list[ReservationChangeMenuEmail]:
        data: dict[str, ReservationChangeMenuEmail] = {}

        for r in result:
            email = r.contact_email
            if not email:
                # a booking made by the staff can have no email, so nobody to tell
                continue
            info = ReservationForAdvise(
                resId=r.id,
                date=r.date,
                bookingRef=r.booking_reference,
                startTime=r.start_time,
                endTime=r.end_time
            )

            if email not in data:
                data[email] = ReservationChangeMenuEmail(
                    contactEmail=email,
                    info=[]
                )
            data[email].info.append(info)
        return list(data.values())


    async def find_reservation_dish(self,listDishesId:int)->list[ReservationChangeMenuEmail]:
        async with await self._get_session() as session:
            query=select( ReservationDAO.id,
                ReservationDAO.contact_email,
                ReservationDAO.booking_reference, TimeSlotDAO.date,
                TimeSlotDAO.start_time,TimeSlotDAO.end_time).where(
                    or_(MenuDishDAO.menu_id==TimeSlotDAO.menu_carte,
                     MenuDishDAO.menu_id==TimeSlotDAO.menu_set),
                    TimeSlotDAO.id==ReservationDAO.slot_id,
                    ReservationDAO.status==ReservationStatus.CONFIRMED.value,
                    TimeSlotDAO.status==SlotStatus.OPEN.value,
                    MenuDishDAO.dish_id.in_(listDishesId)
                ).distinct()
            result = await session.execute(query)
            result=result.all()
        return self.compact_info_for_email(result)

    async def upsert_menu(self,menu:MenuRequest)->MenusRecord:
        async with await self._get_session() as session:
            async with session.begin():
                if menu.menuId is None:
                    menuRes=await self.insert_menu(session,menu)
                else:
                    menuRes=await self.update_menu(session,menu)
                return menuRes

    async def insert_menu(self,session:AsyncSession,menu:MenuRequest)->MenusRecord:
        result=await session.execute(insert(MenusDAO).values(
            {
                "name": menu.name,
                "is_fixed": menu.isFixed,
                "notes": menu.notes,
                "price": menu.price,
                "currency": menu.currency
            }
        ).returning(MenusDAO))
        newMenu=result.scalar().to_domain()
        #add dish
        for dish in menu.modifyDishes:
            if dish.action==DishAction.CANCEL:
                raise ConflictError("you cannot cancel dish when create a new menu")
            if dish.action==DishAction.ADD:
                await session.execute(insert(MenuDishDAO).values(menu_id=newMenu.id,dish_id=dish.id))
        
        #add timeslot
        timeSlotDict = {req.id: req for req in menu.timeSlotId}
        keys=timeSlotDict.keys()
        
        if menu.timeSlotId:
            time_slot=await session.execute(select(TimeSlotDAO,).where(
                    TimeSlotDAO.id.in_(keys)
                    ))
            time_slot=time_slot.scalars().all()

            if len(time_slot) != len(keys):
                raise NotFoundError("One or more time slots were not found")
            
            for ts in time_slot:
                if not check_time_employee_changeMenu(ts):
                    raise ConflictError("you can not modify a past time slot")
                req=timeSlotDict[ts.id]

                if req.action == MenuTimeSlotAction.ADD:
                    if menu.isFixed:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_set=newMenu.id)
                            .where(TimeSlotDAO.id == ts.id)
                        )
                    else:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_carte=newMenu.id)
                            .where(TimeSlotDAO.id == ts.id)
                        )

                elif req.action == MenuTimeSlotAction.CANCEL:
                    raise ConflictError("you can not cancel menu when you create a new menu")  
        await session.commit()
        return await self.get_menu(newMenu.id)

    async def update_menu(self,session:AsyncSession,menu:MenuRequest)->MenusRecord:
        id=menu.menuId
        future = False
        past = False
        result=await session.execute(select(TimeSlotDAO,).where(
            or_(id==TimeSlotDAO.menu_carte, 
                id==TimeSlotDAO.menu_set)
        ))
        listTimeSlot=result.scalars().all()
        #where is the menu?
        for r in listTimeSlot:
            if check_time_employee_changeMenu(r):
                "is there something in the future?"
                future=True
            else:
                "is there something in the past?"
                past=True

        menu_old = await session.execute(select(MenusDAO).where(MenusDAO.id == id))
        menu_old = menu_old.scalar_one_or_none()
        if menu_old is None:
            raise NotFoundError("Menu not found")
        old_isFixed=menu_old.is_fixed
        
        # PO #59: a change reaches only the time slots it is for, the others keep the menu as it was
        futureIds={ts.id for ts in listTimeSlot if check_time_employee_changeMenu(ts)}
        changedIds=futureIds if menu.forTimeSlots is None else set(menu.forTimeSlots)
        if not changedIds <= futureIds:
            raise ConflictError("the change is for a time slot that does not use this menu or has already started")
        if past==True or changedIds!=futureIds:
            "if is in the past or in a time slot left out of the change"
            newMenu:MenusRecord=await self.clone_menu(session,menu_old,changedIds)
            id=newMenu.id
        #update
        try:
            result=await session.execute(update(MenusDAO).values(
                {
                    "name": menu.name,
                    "is_fixed": menu.isFixed,
                    "notes": menu.notes,
                    "price": menu.price,
                    "currency": menu.currency
                }
            ).where(MenusDAO.id==id).returning(MenusDAO))
            result.scalar().to_domain()
        except:
            raise NotFoundError("Menu not found")

        #change dish
        for dish in menu.modifyDishes:
            if dish.action==DishAction.CANCEL:
                await session.execute(delete(MenuDishDAO).where(MenuDishDAO.menu_id==id,MenuDishDAO.dish_id==dish.id))
            if dish.action==DishAction.ADD:
                try:
                    await session.execute(insert(MenuDishDAO).values(menu_id=id,dish_id=dish.id))
                except: 
                    raise ConflictError(f"the dish {dish.id} is in menu yet")
        #change menu reference if change isFixed
        if(old_isFixed!=menu.isFixed):
            for ts in listTimeSlot:
                #ts is before the clone
                if ts.id in changedIds:
                    if (ts.menu_set if menu.isFixed else ts.menu_carte) is not None:
                        #a time slot has one menu of each kind, the other one must not be overwritten
                        raise ConflictError("the time slot already has a menu of this kind")
                    if menu.isFixed:
                        await session.execute(update(TimeSlotDAO)
                        .values(menu_set=id,menu_carte=None).where(TimeSlotDAO.id == ts.id))
                    else:
                        await session.execute(update(TimeSlotDAO).values(menu_set=None,menu_carte=id).where(TimeSlotDAO.id == ts.id))
        
        #update menu references
        timeSlotDict = {req.id: req for req in menu.timeSlotId}
        keys=timeSlotDict.keys()
        if menu.timeSlotId:
            time_slot=await session.execute(select(TimeSlotDAO,).where(
                    TimeSlotDAO.id.in_(keys)
                    ))
            time_slot=time_slot.scalars().all()
            if len(time_slot) != len(keys):
                raise NotFoundError("One or more time slots were not found")
            
            for ts in time_slot:
                if not check_time_employee_changeMenu(ts):
                    raise ConflictError("you can not modify a past time slot")
                req=timeSlotDict[ts.id]

                if req.action == MenuTimeSlotAction.ADD:
                    if menu.isFixed:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_set=id)
                            .where(TimeSlotDAO.id == ts.id)
                        )
                    else:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_carte=id)
                            .where(TimeSlotDAO.id == ts.id)
                        )

                elif req.action == MenuTimeSlotAction.CANCEL:
                    if menu.isFixed:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_set=None)
                            .where(TimeSlotDAO.id == ts.id)
                        )
                    else:
                        await session.execute(update(TimeSlotDAO)
                            .values(menu_carte=None)
                            .where(TimeSlotDAO.id == ts.id)
                        )     

        await session.commit()    
        return await self.get_menu(id)       

    async def get_menu_list(self)->list[MenusRecord]:
        async with await self._get_session() as session:
            list=[]
            result=await session.execute(select(MenusDAO).where(MenusDAO.show==True))
            for r in result.scalars().all():
                list.append(r.to_domain())
            return list

    async def get_menu(self,id:int)->MenusRecord|None:
        async with await self._get_session() as session:
            #find menu
            result=await session.execute(select(MenusDAO).where(MenusDAO.id==id))
            menu=result.scalar_one_or_none()
            if menu is None:
                return None
            #find dishes
            result=await session.execute(select(MenuDishDAO.dish_id).where(MenuDishDAO.menu_id==id))
            dishes:list[int]=result.scalars().all()
            menu=menu.to_domain()
            menu.dishes=[]
            if dishes:
                #take dish
                menu.dishes= await self.get_dishes(dishes)
            

            #take timeSlots
            result= await session.execute(select(TimeSlotDAO.id,TimeSlotDAO.date,
                TimeSlotDAO.start_time,TimeSlotDAO.end_time,
                TimeSlotDAO.meal_type
            ).where(or_(TimeSlotDAO.menu_carte==id,TimeSlotDAO.menu_set==id)))
            menu.timeslots=[]
            for r in result.all():
                menu.timeslots.append(
                    SlotForMenu(
                        slotId=r.id,
                        date=r.date,
                        startTime=r.start_time,
                        endTime=r.end_time,
                        mealType=r.meal_type
                    )
                )
            return menu 
        
    async def get_dishes(self,dishes:list[int]|None)->list[DishesRecord]:
        async with await self._get_session() as session:
            query = select(DishesDAO, AllergenesDAO).outerjoin(
                        DishAllergenDAO,
                        DishesDAO.id == DishAllergenDAO.dish_id
                    ).outerjoin(
                        AllergenesDAO,
                        DishAllergenDAO.allergen_id == AllergenesDAO.id
                    )
            
            if dishes:
               query=query.where(DishesDAO.id.in_(dishes))
            else:
                query=query.where(DishesDAO.show==True)
            result=await session.execute(query)
            result=result.all()
            dishes_dict = {}
            for dish, allergen in result:
                if dish.id not in dishes_dict:
                    dishes_dict[dish.id] = DishesRecord(
                        id=dish.id,
                        name=dish.name,
                        description=dish.description,
                        ingredients=dish.ingredients,
                        category=dish.category,
                        imageId=dish.image_id,
                        price=dish.price,
                        currency=dish.currency,
                        createdAt=dish.created_at,
                        updatedAt=dish.updated_at,
                        allergenes=[]
                    )
                if allergen:
                    if allergen.id not in [a.id for a in dishes_dict[dish.id].allergenes]:
                        dishes_dict[dish.id].allergenes.append(
                            AllergenesRecord(
                                id=allergen.id,
                                name=allergen.name
                            )
                        )
            return list(dishes_dict.values())

    async def get_allergenes(self)->list[AllergenesRecord]:
        async with await self._get_session() as session:
            result=await session.execute(select(AllergenesDAO))
            return result.scalars().all()

    async def find_reservation_menu(self, menuId:int, slotIds:set[int], changed:bool)->list[ReservationChangeMenuEmail]:
        """The bookings to warn: the ones of the time slots that got or lost the menu,
        and, when the menu itself changed, the ones of every time slot served with it"""
        reached=[TimeSlotDAO.id.in_(slotIds)]
        if changed:
            reached.append(or_(menuId==TimeSlotDAO.menu_carte, menuId==TimeSlotDAO.menu_set))
        async with await self._get_session() as session:
            query=select(ReservationDAO.id,
            ReservationDAO.contact_email,
            ReservationDAO.booking_reference, TimeSlotDAO.date,
            TimeSlotDAO.start_time,TimeSlotDAO.end_time).where(
                or_(*reached),
                TimeSlotDAO.id==ReservationDAO.slot_id,
                ReservationDAO.status==ReservationStatus.CONFIRMED.value,
                TimeSlotDAO.status==SlotStatus.OPEN.value,
            ).distinct()
            result = await session.execute(query)
            result=result.all()
            return self.compact_info_for_email(result)