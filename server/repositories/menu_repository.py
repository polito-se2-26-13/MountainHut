from datetime import datetime
import sqlite3
from typing import Optional
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.sqlite import insert
from server.database import AsyncSessionLocal
from server.models.DAO.menu import AllergenesDAO, DishesDAO, DishAllergenDAO, MenuDishDAO, MenusDAO
from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.DTO.menu_dto import AllergenesRecord, DishRequest, DishesRecord, MenuRequest, MenusRecord, ReservationChangeMenuEmail, ReservationForAdvise
from server.models.DTO.slot_dto import SlotForMenu
from server.models.enum.action_menu import DishAction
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
                dishList=[]
                for d in dishes:
                    values = {
                        "name": d.name,
                        "description": d.description,
                        "ingredients": d.ingredients,
                        "category": d.category,
                        "price": f"{d.price:.2f}",
                        "currency": d.currency,
                        "image_id": d.imageId
                    }
                    if d.id is not None:
                        values["id"] = d.id
                    stmt = insert(DishesDAO).values(**values).returning(DishesDAO)
                    #update
                    stmt = stmt.on_conflict_do_update(
                        index_elements=["id"],
                        set_=values
                    ).returning(DishesDAO)
                    try:
                        result = await session.execute(stmt)

                    except IntegrityError as e:
                        error_code = e.orig.sqlite_errorcode

                        if error_code == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                            raise ConflictError(f"A dish with name {d.name} already exists")

                        if error_code == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
                            raise NotFoundError(f"The image {d.imageId} in the dish {d.name} is not uploaded yet")

                        raise
                    dish:DishesRecord = result.scalar_one().to_domain()
                    allergenes=[]
                    if d.id !=None:
                        await session.execute(delete(DishAllergenDAO).where(DishAllergenDAO.dish_id==dish.id))
                    for a in d.allergenes:
                        try:
                            await session.execute(insert(DishAllergenDAO).values(dish_id=dish.id,allergen_id=a))
                        except:
                            raise NotFoundError(f"allergen not found in dish {d.name}")
                        allergen=await session.execute(select(AllergenesDAO).where(AllergenesDAO.id==a))
                        allergenes.append(allergen.scalar_one().to_domain())

                    dish.allergenes=allergenes
                    dishList.append(dish)
                    
                return dishList

    @staticmethod
    def compact_info_for_email(result)->list[ReservationChangeMenuEmail]:
        data: dict[str, ReservationChangeMenuEmail] = {}

        for r in result:
            email = r.contact_email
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


    async def find_time_slot_dish(self,listDishesId:int)->list[ReservationChangeMenuEmail]:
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

    async def upsert_menu(self,menu: MenuRequest)->MenusRecord:
             async with await self._get_session() as session:
                async with session.begin():
                    #insert
                    values = {
                        "name":menu.name,
                        "is_fixed":menu.isFixed,
                        "notes":menu.notes,
                        "price":f"{menu.price:.2f}",
                        "currency":menu.currency
                    }
                    if menu.menuId is not None:
                        values["id"] = menu.menuId
                    stmt = insert(MenusDAO).values(**values).returning(MenusDAO)
                    #update
                    stmt = stmt.on_conflict_do_update(
                        index_elements=["id"],
                        set_=values
                    ).returning(MenusDAO)
                    try:
                        result=await session.execute(stmt)
                    except IntegrityError as e:
                        error_code = e.orig.sqlite_errorcode

                        if error_code == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                            raise ConflictError(f"A menù with name {menu.name} already exists")
                    
                    menuRecord:MenusRecord = result.scalar_one().to_domain()
                    for dish in menu.modifyDishes:
                        try:
                            if dish.action==DishAction.ADD:
                                print("ADD:", menuRecord.id, dish.id)
                                await session.execute(
                                    insert(MenuDishDAO).values(
                                        dish_id=dish.id,
                                        menu_id=menuRecord.id))
                                existing = await session.execute(
                                    select(MenuDishDAO).where(
                                        MenuDishDAO.menu_id == menuRecord.id,
                                        MenuDishDAO.dish_id == dish.id
                                    )
                                )
                                print("ASSOCIAZIONE ESISTENTE:", existing.scalars().all())
                            elif(dish.action==DishAction.CANCEL):
                                await session.execute(
                                    delete(MenuDishDAO).where(
                                        MenuDishDAO.dish_id==dish.id,
                                        MenuDishDAO.menu_id==menuRecord.id
                                    )
                                )
                            else:
                                raise Exception()
                        except:
                            raise ConflictError(f"the dish {dish.id} can not perform the action {dish.action}")
                    
                    for id in menu.timeSlotId:
                        timeSlot=await session.execute(select(TimeSlotDAO).where(TimeSlotDAO.id==id))
                        timeSlot=timeSlot.scalar_one()
                        if check_time_employee_changeMenu(timeSlot):
                            ConflictError("cannot modify menu at slot alredy start")
                        if datetime.combine(timeSlot.date, timeSlot.start_time) < datetime.now():
                            raise ConflictError("The time slot has already passed")
                        if menu.isFixed:
                            values = {"menu_set": menuRecord.id}
                            if timeSlot.menu_carte == menuRecord.id:
                                values["menu_carte"] = None

                        else:
                            values = {"menu_carte": menuRecord.id}
                            if timeSlot.menu_set == menuRecord.id:
                                values["menu_set"] = None

                        await session.execute(update(TimeSlotDAO)
                            .where(TimeSlotDAO.id == id).values(**values)
                        )
                return await self.get_menu(menuRecord.id)

    async def get_menu_list(self)->list[MenusRecord]:
        async with await self._get_session() as session:
            list=[]
            result=await session.execute(select(MenusDAO))
            for r in result.scalars().all():
                list.append(r.to_domain())
            return list

    async def get_menu(self,id:int)->MenusRecord|None:
        async with await self._get_session() as session:
            #find menu
            result=await session.execute(select(MenusDAO).where(MenusDAO.id==id))
            menu=result.scalar_one_or_none()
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
            query=select(DishesDAO,AllergenesDAO).where(
                                DishesDAO.id==DishAllergenDAO.dish_id,
                                AllergenesDAO.id==DishAllergenDAO.allergen_id
                            )
            if dishes:
               query=query.where(DishesDAO.id.in_(dishes))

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

    async def find_time_slot_menu(self, menuId:int)->list[ReservationChangeMenuEmail]:
        async with await self._get_session() as session:
            query=select(ReservationDAO.id,
            ReservationDAO.contact_email,
            ReservationDAO.booking_reference, TimeSlotDAO.date,
            TimeSlotDAO.start_time,TimeSlotDAO.end_time).where(
                or_(menuId==TimeSlotDAO.menu_carte,
                    menuId==TimeSlotDAO.menu_set),
                TimeSlotDAO.id==ReservationDAO.slot_id,
                ReservationDAO.status==ReservationStatus.CONFIRMED.value,
                TimeSlotDAO.status==SlotStatus.OPEN.value,
            ).distinct()
            result = await session.execute(query)
            result=result.all()
            return self.compact_info_for_email(result)