"""Unit tests of MH-09, repeat a weekly schedule: copyWeek of the SlotController finds the week of the slots
and checks them, with the repository replaced, so that only its rules run."""
from datetime import datetime, time, timedelta
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest

from server.controllers.slot_controller import SlotController
from server.models.DTO.slot_dto import SlotCreation, Table
from server.models.error.conflict_error import ConflictError
from server.models.error.unprocessable_content import UnprocessableContent

TODAY = datetime.now(ZoneInfo("Europe/Rome")).date()
THIS_MONDAY = TODAY - timedelta(days=TODAY.weekday())
# the first week that can be copied onto
MONDAY = THIS_MONDAY + timedelta(days=7)
SUNDAY = MONDAY + timedelta(days=6)


def slot(day, start=time(12, 0), end=time(14, 0)):
    return SlotCreation(date=day, startTime=start, endTime=end, mealType="Lunch", tables=[Table(tableNumber="A", seats=6)])


@pytest.fixture
def controller():
    controller = SlotController()
    controller.repo = AsyncMock()
    return controller


async def test_the_slots_replace_the_week_from_its_monday_to_its_sunday(controller):
    slots = [slot(MONDAY), slot(MONDAY + timedelta(days=2)), slot(SUNDAY)]

    result = await controller.copyWeek(slots)

    assert result.slotAdded == 3
    controller.repo.replace_week_schedule.assert_awaited_once_with(slots, MONDAY, SUNDAY)


async def test_the_week_is_found_also_from_a_slot_on_sunday(controller):
    slots = [slot(SUNDAY)]

    await controller.copyWeek(slots)

    controller.repo.replace_week_schedule.assert_awaited_once_with(slots, MONDAY, SUNDAY)


async def test_a_slot_can_start_when_the_one_before_ends(controller):
    # sent out of order, as the check of the overlaps puts the slots of a day in time order first
    slots = [slot(MONDAY, time(14, 0), time(16, 0)), slot(MONDAY, time(12, 0), time(14, 0))]

    assert (await controller.copyWeek(slots)).slotAdded == 2


@pytest.mark.parametrize("slots, error, message", [
    ([], UnprocessableContent, "at least one slot"),
    ([slot(MONDAY), slot(MONDAY + timedelta(days=7))], UnprocessableContent, "same week"),
    ([slot(MONDAY, time(12, 0), time(14, 0)), slot(MONDAY, time(13, 0), time(15, 0))], ConflictError, "overlaps"),
    ([slot(THIS_MONDAY)], UnprocessableContent, "already started"),
])
async def test_a_wrong_week_is_refused_and_nothing_is_saved(controller, slots, error, message):
    with pytest.raises(error, match=message):
        await controller.copyWeek(slots)
    controller.repo.replace_week_schedule.assert_not_awaited()
