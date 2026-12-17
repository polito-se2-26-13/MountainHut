"""MH-11 - View meal details.

Unit tests of reading the meal times and the menu of each meal, against SlotRepository on a
temporary SQLite:
- the meals of a date are listed in time order, with the tables they offer;
- a meal without tables is still listed, with none;
- the whole schedule is listed by date and then by time;
- each meal carries the menus the page shows (the fixed one and the à la carte one);
- the details give the times as HH:MM.
"""
from datetime import date, time, timedelta

import pytest_asyncio
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from server.database import AsyncSessionLocal, Base, engine
from server.models.DAO.menu import MenusDAO
from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import SlotTableDAO, TimeSlotDAO
from server.repositories.slot_repository import SlotRepository
from server.service.mapper_service import slots_details_to_response

DAY = date.today() + timedelta(days=7)
OTHER_DAY = DAY + timedelta(days=1)


@pytest_asyncio.fixture(autouse=True)
async def isolated_test_database(tmp_path):
    """Give every test its own temporary SQLite database."""
    from server.main import app  # noqa: F401 - register all mapped models

    path = tmp_path / "mh11_view_meal_details.db"
    sync_engine = create_engine(f"sqlite:///{path}")
    async_engine = create_async_engine(
        f"sqlite+aiosqlite:///{path}", poolclass=NullPool
    )
    Base.metadata.create_all(bind=sync_engine)
    AsyncSessionLocal.configure(bind=async_engine)
    try:
        yield
    finally:
        AsyncSessionLocal.configure(bind=engine)
        await async_engine.dispose()
        sync_engine.dispose()


async def add_menu(name, *, fixed=False):
    async with AsyncSessionLocal() as session:
        menu = MenusDAO(name=name, is_fixed=fixed)
        session.add(menu)
        await session.commit()
        return menu.id


async def add_meal(day, start, end, *, meal="Lunch", tables=(), fixed_menu=None, alacarte_menu=None):
    """One meal service of the hut, with the tables it offers and the menus it is served with."""
    async with AsyncSessionLocal() as session:
        slot = TimeSlotDAO(
            date=day, start_time=start, end_time=end, meal_type=meal,
            menu_set=fixed_menu, menu_carte=alacarte_menu,
        )
        session.add(slot)
        await session.flush()
        for number, seats in tables:
            table = TableDAO(table_number=number, capacity=seats)
            session.add(table)
            await session.flush()
            session.add(SlotTableDAO(slot_id=slot.id, table_id=table.id, available_seats=seats))
        await session.commit()
        return slot.id


async def test_the_meals_of_a_day_are_listed_in_time_order():
    late = await add_meal(DAY, time(19, 0), time(20, 0), meal="Dinner")
    early = await add_meal(DAY, time(12, 0), time(13, 0))
    await add_meal(OTHER_DAY, time(8, 0), time(9, 0), meal="Breakfast")

    listed = await SlotRepository().get_slot_time(DAY)

    assert [slot.id for slot, _ in listed] == [early, late]


async def test_the_meals_of_a_date_show_the_tables_they_offer():
    await add_meal(DAY, time(12, 0), time(13, 0), tables=[("T1", 4), ("T2", 2)])

    listed = await SlotRepository().get_slot_time(DAY)

    assert [(table.tableNumber, table.seats) for table in listed[0][1]] == [("T1", 4), ("T2", 2)]


async def test_a_meal_without_tables_is_still_listed():
    slot = await add_meal(DAY, time(12, 0), time(13, 0))

    listed = await SlotRepository().get_slot_time(DAY)

    assert [(meal.id, tables) for meal, tables in listed] == [(slot, [])]


async def test_the_whole_schedule_is_listed_by_date_and_time():
    later_day = await add_meal(OTHER_DAY, time(8, 0), time(9, 0), meal="Breakfast")
    evening = await add_meal(DAY, time(19, 0), time(20, 0), meal="Dinner")
    noon = await add_meal(DAY, time(12, 0), time(13, 0))

    listed = await SlotRepository().get_slot_time()

    assert [slot.id for slot, _ in listed] == [noon, evening, later_day]


async def test_the_details_carry_the_menus_and_the_times_the_page_shows():
    fixed = await add_menu("Mountain set menu", fixed=True)
    carte = await add_menu("A la carte")
    await add_meal(
        DAY, time(9, 0), time(10, 0), meal="Breakfast",
        tables=[("T1", 4)], fixed_menu=fixed, alacarte_menu=carte,
    )

    details = slots_details_to_response(await SlotRepository().get_slot_time(DAY))

    assert len(details) == 1
    assert (details[0].startTime, details[0].endTime) == ("09:00", "10:00")
    assert details[0].mealType == "Breakfast"
    assert (details[0].fixedMenuId, details[0].alacarteMenuId) == (fixed, carte)
    assert [table.tableNumber for table in details[0].tables] == ["T1"]
