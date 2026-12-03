from typing import Optional
from server.database import AsyncSessionLocal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select,func
from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import TimeSlotDAO, SlotTableDAO
from server.models.DAO.reservation import ReservationDAO
from server.models.enum.reservation_status import ReservationStatus
from server.models.DTO.slot_dto import SlotCreation, Table
from server.models.error.conflict_error import ConflictError
from datetime import date, time, datetime

class SlotRepository:

    def __init__(self, session: Optional[AsyncSession] = None):
        self._session = session

    async def _get_session(self) -> AsyncSession:
        return self._session or AsyncSessionLocal()

    async def find_slot_time(self, date:date,startTime:time,endTime:time)->TimeSlotDAO|None:
        # the meal is not part of the search: a second slot at the same time could be booked twice by a hiker
        async with await self._get_session() as session:
            result = await session.execute(
                select(TimeSlotDAO).where(
                    TimeSlotDAO.date == date,
                    func.time(TimeSlotDAO.start_time) == startTime.strftime("%H:%M:%S"),
                    func.time(TimeSlotDAO.end_time) == endTime.strftime("%H:%M:%S"),
                )
            )

            return result.scalar_one_or_none()

    async def find_overlapping_slot(self, date:date,startTime:time,endTime:time)->TimeSlotDAO|None:
        """Another slot of the same day that starts before this one ends and ends after it starts.
        The slot with exactly the same times is the one being saved again, so it does not count."""
        start,end=startTime.strftime("%H:%M:%S"),endTime.strftime("%H:%M:%S")
        # func.time reads both formats the database holds, 12:00:00 and 12:00:00.000000
        slot_start,slot_end=func.time(TimeSlotDAO.start_time),func.time(TimeSlotDAO.end_time)
        async with await self._get_session() as session:
            result = await session.execute(
                select(TimeSlotDAO).where(
                    TimeSlotDAO.date == date,
                    slot_start < end,
                    slot_end > start,
                    ~((slot_start == start) & (slot_end == end)),
                )
            )
            return result.scalars().first()

    async def add_slot_time(self,slot:SlotCreation)->TimeSlotDAO:
        async with await self._get_session() as session:
            slotTime=TimeSlotDAO(
                date=slot.date,
                start_time=slot.startTime,
                end_time=slot.endTime,
                meal_type=slot.mealType
            )
            session.add(slotTime)
            await session.commit()
            await session.refresh(slotTime)
            return slotTime

    async def find_table(self,table_number:str)-> TableDAO|None:
        """The table with this name, without looking at upper and lower case: "t1" is T1, not a second table
        with other seats (PO #47); an exact match comes first where a database already has both"""
        async with await self._get_session() as session:
            result=await session.execute(select(TableDAO).where(
                func.lower(TableDAO.table_number)==table_number.lower())
                .order_by((TableDAO.table_number==table_number).desc()))
            return result.scalars().first()
        
    async def add_table(self,table_number:str,capacity:int,location:str|None=None)->TableDAO:
        async with await self._get_session() as session:
            table=TableDAO(table_number=table_number,capacity=capacity,location=location)
            session.add(table)
            await session.commit()
            await session.refresh(table)
            return table

    async def transaction_add_table(self,slotTime:TimeSlotDAO,tables:list[tuple[TableDAO,int]])->list[Table]:
        table_list = []
        async with await self._get_session() as session:
            try:
                # the slot was read in another session, so its meal is written here with the tables
                (await session.get(TimeSlotDAO,slotTime.id)).meal_type=slotTime.meal_type
                for t,seat in tables:
                    slotTable=await session.execute(select(SlotTableDAO).where(
                        SlotTableDAO.table_id==t.id,
                        SlotTableDAO.slot_id==slotTime.id
                    ))
                    result=slotTable.scalar_one_or_none()
                    if result is None:
                        session.add(SlotTableDAO(
                            slot_id =slotTime.id,
                            table_id= t.id,
                            available_seats=seat,
                            is_available=True
                        ))
                    else:
                        result.available_seats = seat
                        result.is_available = True
                    table_list.append(Table(
                        tableNumber=t.table_number,
                        seats=seat
                    ))
                    await session.flush()

            except :
                await session.rollback()
                raise
            
            await session.commit()
            return table_list

    async def replace_week_schedule(
        self, slots: list[SlotCreation], week_start: date, week_end: date
    ) -> None:
        """Replace one week's slots and tables atomically, unless it has reservations."""
        async with await self._get_session() as session:
            async with session.begin():
                reservation = await session.execute(
                    select(ReservationDAO.id)
                    .join(TimeSlotDAO, ReservationDAO.slot_id == TimeSlotDAO.id)
                    .where(
                        TimeSlotDAO.date.between(week_start, week_end),
                        # a cancelled booking holds no seats, so it does not stop the copy
                        ReservationDAO.status == ReservationStatus.CONFIRMED.value,
                    )
                    .limit(1)
                )
                if reservation.scalar_one_or_none() is not None:
                    raise ConflictError("That week has bookings, so it cannot be replaced.")

                current_slots = await session.execute(
                    select(TimeSlotDAO).where(TimeSlotDAO.date.between(week_start, week_end))
                )
                for current_slot in current_slots.scalars().all():
                    await session.delete(current_slot)

                tables_by_number: dict[str, TableDAO] = {}
                for slot in slots:
                    slot_tables: list[tuple[TableDAO, int]] = []
                    for table in slot.tables:
                        # "t1" is table T1, as in find_table
                        existing_table = tables_by_number.get(table.tableNumber.lower())
                        if existing_table is None:
                            result = await session.execute(
                                select(TableDAO)
                                .where(func.lower(TableDAO.table_number) == table.tableNumber.lower())
                                .order_by((TableDAO.table_number == table.tableNumber).desc())
                            )
                            existing_table = result.scalars().first()
                            if existing_table is None:
                                existing_table = TableDAO(
                                    table_number=table.tableNumber,
                                    capacity=table.seats,
                                )
                                session.add(existing_table)
                                await session.flush()
                            tables_by_number[table.tableNumber.lower()] = existing_table
                        # PO issue 47: a table always has the seats it was defined with
                        if existing_table.capacity != table.seats:
                            raise ConflictError(
                                f"table {table.tableNumber} has {existing_table.capacity} seats"
                            )
                        slot_tables.append((existing_table, table.seats))

                    new_slot = TimeSlotDAO(
                        date=slot.date,
                        start_time=slot.startTime,
                        end_time=slot.endTime,
                        meal_type=slot.mealType,
                    )
                    session.add(new_slot)
                    await session.flush()
                    session.add_all(
                        SlotTableDAO(
                            slot_id=new_slot.id,
                            table_id=table.id,
                            available_seats=seats,
                            is_available=True,
                        )
                        for table, seats in slot_tables
                    )

    async def get_slot_time(self, date: Optional[date] = None):
        async with await self._get_session() as session:
            # outer joins, so a slot without tables is listed too, with no tables (PO issue 17: it exists with 0 seats)
            query = (
                select(TimeSlotDAO, TableDAO.table_number,SlotTableDAO.available_seats)
                .outerjoin(SlotTableDAO, SlotTableDAO.slot_id == TimeSlotDAO.id)
                .outerjoin(TableDAO, TableDAO.id == SlotTableDAO.table_id)
                # by time, and the tables of a slot in the order they were added
                .order_by(TimeSlotDAO.date, func.time(TimeSlotDAO.start_time), SlotTableDAO.id)
            )
            if date is not None:
                query = query.where(TimeSlotDAO.date==date)

            result = await session.execute(query)
            rows = result.all()

            slots = {}
            for slot, table_number, available_seats in rows:
                if slot.id not in slots:
                    slots[slot.id] = [slot, []]
                if table_number is None:
                    continue
                slots[slot.id][1].append(Table(
                        tableNumber=table_number,
                        seats=available_seats
                    ))
            return [
                (slot, tables)
                for slot, tables in slots.values()
            ]

    async def get_time(self)->list[TimeSlotDAO]:
        async with await self._get_session() as session:
            result=await session.execute(select(TimeSlotDAO))
            return result.scalars().all()

    async def get_table(self)->list[TableDAO]:
            async with await self._get_session() as session:
                result=await session.execute(select(TableDAO))
                return result.scalars().all()
    