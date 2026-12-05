"""Unit tests for MH-09: Repeat a weekly schedule."""

import pytest
from unittest.mock import AsyncMock
from datetime import date, time, datetime, timedelta
from zoneinfo import ZoneInfo

from server.controllers.slot_controller import SlotController
from server.models.DTO.slot_dto import SlotCreation, Table
from server.models.error.conflict_error import ConflictError
from server.models.error.unprocessable_content import UnprocessableContent


def next_monday():
    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    return today + timedelta(days=7 - today.weekday())


def make_slot(slot_date, start=time(12, 0), end=time(14, 0)):
    return SlotCreation(
        date=slot_date,
        startTime=start,
        endTime=end,
        mealType="Lunch",
        tables=[
            Table(tableNumber="A", seats=6)
        ]
    )


@pytest.fixture
def setup_controller():
    controller = SlotController()
    controller.repo = AsyncMock()
    return controller


@pytest.mark.asyncio
async def test_copy_weekly_schedule_successfully(setup_controller):
    controller = setup_controller
    monday = next_monday()

    slots = [
        make_slot(monday),
        make_slot(monday + timedelta(days=1)),
        make_slot(monday + timedelta(days=2)),
        make_slot(monday + timedelta(days=6))
    ]

    result = await controller.copyWeek(slots)

    assert result.slotAdded == 4

    controller.repo.replace_week_schedule.assert_awaited_once_with(
        slots,
        monday,
        monday + timedelta(days=6)
    )


@pytest.mark.asyncio
async def test_copy_week_rejects_empty_slots(setup_controller):
    controller = setup_controller

    with pytest.raises(UnprocessableContent):
        await controller.copyWeek([])

    controller.repo.replace_week_schedule.assert_not_awaited()


@pytest.mark.asyncio
async def test_copy_week_rejects_slots_from_different_weeks(setup_controller):
    controller = setup_controller
    monday = next_monday()

    slots = [
        make_slot(monday),
        make_slot(monday + timedelta(days=7))
    ]

    with pytest.raises(UnprocessableContent):
        await controller.copyWeek(slots)

    controller.repo.replace_week_schedule.assert_not_awaited()


@pytest.mark.asyncio
async def test_copy_week_rejects_overlapping_slots(setup_controller):
    controller = setup_controller
    monday = next_monday()

    slots = [
        make_slot(monday, time(12, 0), time(14, 0)),
        make_slot(monday, time(13, 0), time(15, 0))
    ]

    with pytest.raises(ConflictError):
        await controller.copyWeek(slots)

    controller.repo.replace_week_schedule.assert_not_awaited()


@pytest.mark.asyncio
async def test_copy_week_rejects_started_target_week(setup_controller):
    controller = setup_controller

    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    current_monday = today - timedelta(days=today.weekday())

    slots = [make_slot(current_monday)]

    with pytest.raises(UnprocessableContent):
        await controller.copyWeek(slots)

    controller.repo.replace_week_schedule.assert_not_awaited()


@pytest.mark.asyncio
async def test_copy_week_accepts_non_overlapping_slots(setup_controller):
    controller = setup_controller
    monday = next_monday()

    slots = [
        make_slot(monday, time(12, 0), time(14, 0)),
        make_slot(monday, time(14, 0), time(16, 0))
    ]

    result = await controller.copyWeek(slots)

    assert result.slotAdded == 2

    controller.repo.replace_week_schedule.assert_awaited_once()


@pytest.mark.asyncio
async def test_copy_week_accepts_sunday_slot(setup_controller):
    controller = setup_controller
    monday = next_monday()
    sunday = monday + timedelta(days=6)

    slots = [make_slot(sunday)]

    result = await controller.copyWeek(slots)

    assert result.slotAdded == 1

    controller.repo.replace_week_schedule.assert_awaited_once_with(
        slots,
        monday,
        sunday
    )