"""MH-10 - Define menus (repository level).

Unit tests of the rules the story asks for, against MenuRepository on a temporary SQLite:
- a menu is free text and keeps the basic formatting (bold, italic, item list, sub items);
- a previous menu can be reused and changed without touching the original;
- a menu can be given to a slot only while that slot has not started;
- when the same menu is used by more than one slot, a change reaches only the chosen slot;
- a menu can be removed from the future slots only, the past ones keep it as it was.

It also keeps the plain repository coverage of MenuRepository: creating, updating and
cloning a menu, adding and removing dishes, and reading one menu or the whole list.
"""
from datetime import date, time, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from server.database import AsyncSessionLocal, Base, engine
from server.models.DAO.menu import DishesDAO, MenuDishDAO, MenusDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.DTO.menu_dto import MenuRequest, ModifyDish, ModifyTimeSlot
from server.models.enum.action_menu import DishAction, MenuTimeSlotAction
from server.models.enum.dish_category import DishCategory
from server.models.error.conflict_error import ConflictError
from server.models.error.notfound_error import NotFoundError
from server.repositories.menu_repository import MenuRepository

FORMATTED_NOTES = (
    "**Wild boar stew**\n"
    "* Starters\n"
    "  - Polenta\n"
    "  - Mushrooms\n"
    "_Served with bread_"
)


@pytest_asyncio.fixture(autouse=True)
async def isolated_test_database(tmp_path):
    """Give every test its own temporary SQLite database."""
    from server.main import app  # noqa: F401 - register all mapped models

    path = tmp_path / "mh10_define_menus.db"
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


@pytest.fixture
def change_allowed(monkeypatch):
    """The slot has not started yet, so its menu can still be changed."""
    monkeypatch.setattr(
        "server.repositories.menu_repository.check_time_employee_changeMenu",
        lambda slot: True,
    )


@pytest.fixture
def change_refused(monkeypatch):
    """The slot has already started, so its menu is fixed."""
    monkeypatch.setattr(
        "server.repositories.menu_repository.check_time_employee_changeMenu",
        lambda slot: False,
    )


async def create_slot(session, days_from_today=10):
    slot = TimeSlotDAO(
        date=date.today() + timedelta(days=days_from_today),
        start_time=time(12, 0), end_time=time(14, 0), meal_type="Lunch",
    )
    session.add(slot)
    await session.flush()
    return slot


async def create_dish(session, name="Test Dish"):
    dish = DishesDAO(
        name=name, description="Description", ingredients="Ingredients",
        category=next(iter(DishCategory)), price="15.00", currency="EUR",
        show=True,
    )
    session.add(dish)
    await session.flush()
    return dish


async def create_menu(session, name="Original Menu", is_fixed=False):
    menu = MenusDAO(
        name=name, is_fixed=is_fixed, notes="Original notes",
        price="25.00", currency="EUR", show=True,
    )
    session.add(menu)
    await session.flush()
    return menu


@pytest.mark.asyncio
async def test_free_text_menu_keeps_the_basic_formatting():
    async with AsyncSessionLocal() as session:
        result = await MenuRepository(session).insert_menu(
            session, MenuRequest(name="Autumn menu", notes=FORMATTED_NOTES)
        )

        assert result.notes == FORMATTED_NOTES


@pytest.mark.asyncio
async def test_a_previous_menu_can_be_reused_and_changed_independently():
    async with AsyncSessionLocal() as session:
        original = await create_menu(session, name="Autumn menu")
        dish = await create_dish(session)
        session.add(MenuDishDAO(menu_id=original.id, dish_id=dish.id))
        await session.flush()

        reused = await MenuRepository(session).clone_menu(session, original)
        await session.commit()
        original_id, reused_id = original.id, reused.id

        # the reused menu starts as a copy: same text and same dishes
        assert reused_id != original_id
        assert reused.name == "Autumn menu"
        assert reused.notes == "Original notes"
        assert (await MenuRepository().get_menu(reused_id)).dishes[0].id == dish.id

        # changing the reused menu leaves the previous one as it was
        await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=reused_id, name="Autumn menu (updated)", isFixed=False, notes="New notes",
        ))

    assert (await MenuRepository().get_menu(original_id)).name == "Autumn menu"
    assert (await MenuRepository().get_menu(original_id)).notes == "Original notes"
    assert (await MenuRepository().get_menu(reused_id)).name == "Autumn menu (updated)"


@pytest.mark.asyncio
async def test_a_menu_can_be_given_to_a_slot_that_has_not_started(change_allowed):
    async with AsyncSessionLocal() as session:
        slot = await create_slot(session)
        slot_id = slot.id

        result = await MenuRepository(session).insert_menu(session, MenuRequest(
            name="Future menu",
            timeSlotId=[ModifyTimeSlot(id=slot_id, action=MenuTimeSlotAction.ADD)],
        ))

        async with AsyncSessionLocal() as verify:
            assigned = await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == slot_id)
            )
        assert assigned == result.id


@pytest.mark.asyncio
async def test_a_fixed_menu_is_given_as_the_fixed_menu_of_a_slot(change_allowed):
    async with AsyncSessionLocal() as session:
        slot = await create_slot(session)
        slot_id = slot.id

        result = await MenuRepository(session).insert_menu(session, MenuRequest(
            name="Fixed menu", isFixed=True,
            timeSlotId=[ModifyTimeSlot(id=slot_id, action=MenuTimeSlotAction.ADD)],
        ))

        async with AsyncSessionLocal() as verify:
            assigned = await verify.scalar(
                select(TimeSlotDAO.menu_set).where(TimeSlotDAO.id == slot_id)
            )
        assert assigned == result.id


@pytest.mark.asyncio
async def test_a_menu_cannot_be_given_to_a_slot_that_has_started(change_refused):
    async with AsyncSessionLocal() as session:
        slot = await create_slot(session, days_from_today=-10)

        with pytest.raises(ConflictError):
            await MenuRepository(session).insert_menu(session, MenuRequest(
                name="Past slot menu",
                timeSlotId=[ModifyTimeSlot(id=slot.id, action=MenuTimeSlotAction.ADD)],
            ))


@pytest.mark.asyncio
async def test_a_change_reaches_only_the_chosen_slot(change_allowed):
    async with AsyncSessionLocal() as session:
        original = await create_menu(session)
        selected = await create_slot(session)
        unselected = await create_slot(session)
        selected.menu_carte = original.id
        unselected.menu_carte = original.id
        await session.flush()
        original_id, selected_id, unselected_id = original.id, selected.id, unselected.id

        result = await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=original_id, name="Selected slot version", isFixed=False,
            forTimeSlots=[selected_id],
        ))

        async with AsyncSessionLocal() as verify:
            selected_menu = await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == selected_id)
            )
            unselected_menu = await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == unselected_id)
            )
        assert result.id != original_id
        assert selected_menu == result.id
        assert unselected_menu == original_id


@pytest.mark.asyncio
async def test_a_change_for_a_slot_that_does_not_use_the_menu_is_refused(change_allowed):
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        used = await create_slot(session)
        unused = await create_slot(session)
        used.menu_carte = menu.id
        await session.flush()

        with pytest.raises(ConflictError):
            await MenuRepository(session).update_menu(session, MenuRequest(
                menuId=menu.id, name="Not this slot", isFixed=False,
                forTimeSlots=[unused.id],
            ))


@pytest.mark.asyncio
async def test_a_menu_can_be_removed_from_a_future_slot(change_allowed):
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        slot = await create_slot(session)
        slot.menu_carte = menu.id
        await session.commit()
        menu_id, slot_id = menu.id, slot.id

        await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=menu_id, name=menu.name, isFixed=False,
            timeSlotId=[ModifyTimeSlot(id=slot_id, action=MenuTimeSlotAction.CANCEL)],
        ))

        async with AsyncSessionLocal() as verify:
            assigned = await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == slot_id)
            )
        assert assigned is None


@pytest.mark.asyncio
async def test_a_menu_cannot_be_removed_from_a_slot_that_has_started(change_refused):
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        slot = await create_slot(session, days_from_today=-10)
        slot.menu_carte = menu.id
        await session.commit()
        menu_id, slot_id = menu.id, slot.id

        with pytest.raises(ConflictError):
            await MenuRepository(session).update_menu(session, MenuRequest(
                menuId=menu_id, name=menu.name, isFixed=False,
                timeSlotId=[ModifyTimeSlot(id=slot_id, action=MenuTimeSlotAction.CANCEL)],
            ))

        async with AsyncSessionLocal() as verify:
            assigned = await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == slot_id)
            )
        assert assigned == menu_id


@pytest.mark.asyncio
async def test_a_change_leaves_the_menu_of_a_slot_that_has_started_untouched(change_refused):
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session, name="Old menu")
        slot = await create_slot(session, days_from_today=-10)
        slot.menu_carte = menu.id
        await session.commit()
        menu_id, slot_id = menu.id, slot.id

        result = await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=menu_id, name="New menu", isFixed=False, notes="Changed",
        ))

        assert result.id != menu_id
        assert result.name == "New menu"
        async with AsyncSessionLocal() as verify:
            # the slot that has started keeps the menu it was served with
            assert await verify.scalar(
                select(TimeSlotDAO.menu_carte).where(TimeSlotDAO.id == slot_id)
            ) == menu_id
            assert (await verify.get(MenusDAO, menu_id)).name == "Old menu"


# ---------------------------------------------------------------------------
# Plain repository coverage: creating, updating and cloning a menu, its dish
# links, and the read helpers.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_insert_menu_creates_menu():
    async with AsyncSessionLocal() as session:
        result = await MenuRepository(session).insert_menu(session, MenuRequest(
            name="Test Menu", isFixed=False, notes="Menu notes",
            price=25.0, currency="EUR",
        ))

        assert result.id is not None
        assert result.name == "Test Menu"
        assert result.isFixed is False
        assert result.notes == "Menu notes"
        assert result.price == "25.0"


@pytest.mark.asyncio
async def test_insert_menu_adds_dish():
    async with AsyncSessionLocal() as session:
        dish = await create_dish(session)

        result = await MenuRepository(session).insert_menu(session, MenuRequest(
            name="Menu With Dish",
            modifyDishes=[ModifyDish(id=dish.id, action=DishAction.ADD)],
        ))

        assert [d.id for d in result.dishes] == [dish.id]


@pytest.mark.asyncio
async def test_insert_menu_rejects_cancel_dish():
    async with AsyncSessionLocal() as session:
        dish = await create_dish(session)

        with pytest.raises(ConflictError):
            await MenuRepository(session).insert_menu(session, MenuRequest(
                name="Invalid Menu",
                modifyDishes=[ModifyDish(id=dish.id, action=DishAction.CANCEL)],
            ))


@pytest.mark.asyncio
async def test_insert_menu_rejects_missing_slot():
    async with AsyncSessionLocal() as session:
        with pytest.raises(NotFoundError):
            await MenuRepository(session).insert_menu(session, MenuRequest(
                name="Missing Slot Menu",
                timeSlotId=[ModifyTimeSlot(id=999999, action=MenuTimeSlotAction.ADD)],
            ))


@pytest.mark.asyncio
async def test_update_menu_changes_fields():
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)

        result = await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=menu.id, name="Updated Menu", isFixed=False,
            notes="Updated notes", price=30.0, currency="EUR",
        ))

        assert result.id == menu.id
        assert result.name == "Updated Menu"
        assert result.notes == "Updated notes"
        assert result.price == "30.0"


@pytest.mark.asyncio
async def test_update_menu_adds_dish():
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        dish = await create_dish(session)

        result = await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=menu.id, name=menu.name, isFixed=False,
            modifyDishes=[ModifyDish(id=dish.id, action=DishAction.ADD)],
        ))

        assert [d.id for d in result.dishes] == [dish.id]


@pytest.mark.asyncio
async def test_update_menu_removes_dish():
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        dish = await create_dish(session)
        session.add(MenuDishDAO(menu_id=menu.id, dish_id=dish.id))
        await session.flush()

        result = await MenuRepository(session).update_menu(session, MenuRequest(
            menuId=menu.id, name=menu.name, isFixed=False,
            modifyDishes=[ModifyDish(id=dish.id, action=DishAction.CANCEL)],
        ))

        assert result.dishes == []


@pytest.mark.asyncio
async def test_clone_menu_copies_fields_and_dishes():
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        dish = await create_dish(session)
        session.add(MenuDishDAO(menu_id=menu.id, dish_id=dish.id))
        await session.flush()

        cloned = await MenuRepository.clone_menu(session, menu)

        assert cloned.id != menu.id
        assert cloned.name == menu.name
        assert cloned.isFixed == menu.is_fixed
        assert cloned.notes == menu.notes
        assert cloned.price == menu.price
        assert cloned.currency == menu.currency
        rows = await session.execute(
            select(MenuDishDAO).where(MenuDishDAO.menu_id == cloned.id)
        )
        links = rows.scalars().all()
        assert [link.dish_id for link in links] == [dish.id]


@pytest.mark.asyncio
async def test_get_menu_returns_none_when_missing():
    assert await MenuRepository().get_menu(999999) is None


@pytest.mark.asyncio
async def test_get_menu_returns_menu_and_dishes():
    async with AsyncSessionLocal() as session:
        menu = await create_menu(session)
        dish = await create_dish(session)
        session.add(MenuDishDAO(menu_id=menu.id, dish_id=dish.id))
        await session.flush()
        menu_id, dish_id = menu.id, dish.id
        # commit so the repository, which opens its own session, can read it
        await session.commit()

        result = await MenuRepository().get_menu(menu_id)

        assert result is not None
        assert result.id == menu_id
        assert result.name == menu.name
        assert [d.id for d in result.dishes] == [dish_id]


@pytest.mark.asyncio
async def test_get_menu_list_excludes_hidden_menus():
    async with AsyncSessionLocal() as session:
        visible = await create_menu(session, name="Visible")
        hidden = await create_menu(session, name="Hidden")
        hidden.show = False
        await session.commit()
        visible_id, hidden_id = visible.id, hidden.id

        result = await MenuRepository().get_menu_list()

        ids = [item.id for item in result]
        assert visible_id in ids
        assert hidden_id not in ids
