"""
Unit tests for monitoring slot occupancy (MH-12):
the seat counts of a table in a slot (SlotTableDAO),
and occupancy formatting and retrieval methods of ReservationRepository,
using mocked database sessions to isolate database interactions.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from datetime import date
from unittest.mock import MagicMock
import pytest

from server.models.DAO.time_slot import SlotTableDAO
from server.models.DAO.reservation import (
    ReservationDAO,
    ReservationTableAssignmentDAO,
)
from server.models.enum.reservation_status import ReservationStatus
from server.repositories.reservation_repository import ReservationRepository

def test_occupancy_from_availability():
    """Occupancy data should contain only the fields needed by employees."""
    repository = ReservationRepository()

    availability = {
        "slot_id": 1,
        "date": "2026-12-15",
        "start_time": "12:00",
        "end_time": "14:00",
        "meal_type": "Lunch",
        "status": "OPEN",
        "total_capacity": 20,
        "reserved_seats": 12,
        "remaining_seats": 8,
        "tables": [],
        "party_size": 4,
        "layout": [],
        "layout_summary": "4 seats",
    }

    result = repository._occupancy_from_availability(availability)

    assert result["total_capacity"] == 20
    assert result["reserved_seats"] == 12
    assert result["remaining_seats"] == 8
    assert "tables" in result
    assert "party_size" not in result
    assert "layout" not in result
    assert "layout_summary" not in result


@pytest.mark.asyncio
async def test_get_slot_occupancy():
    """Single-slot occupancy should use availability data."""
    repository = ReservationRepository()

    availability = {
        "slot_id": 1,
        "date": "2026-12-15",
        "start_time": "12:00",
        "end_time": "14:00",
        "meal_type": "Lunch",
        "status": "OPEN",
        "total_capacity": 20,
        "reserved_seats": 12,
        "remaining_seats": 8,
        "tables": [],
    }

    repository.get_slot_availability = AsyncMock(return_value=availability)

    result = await repository.get_slot_occupancy(1)

    repository.get_slot_availability.assert_awaited_once_with(1)
    assert result["slot_id"] == 1
    assert result["reserved_seats"] == 12
    assert result["remaining_seats"] == 8
@pytest.mark.asyncio
async def test_get_slots_occupancy_without_date():
    repository = ReservationRepository()

    slot1 = SimpleNamespace(id=1)
    slot2 = SimpleNamespace(id=2)

    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [slot1, slot2]

    session = AsyncMock()
    session.execute.return_value = result_mock

    repository._get_session = AsyncMock()
    repository._get_session.return_value.__aenter__.return_value = session

    repository.get_slot_occupancy = AsyncMock(
        side_effect=[
            {"slot_id": 1, "reserved_seats": 4},
            {"slot_id": 2, "reserved_seats": 6},
        ]
    )

    result = await repository.get_slots_occupancy()

    assert len(result) == 2
    assert result[0]["reserved_seats"] == 4
    assert result[1]["reserved_seats"] == 6
    repository.get_slot_occupancy.assert_any_await(1)
    repository.get_slot_occupancy.assert_any_await(2)

@pytest.mark.asyncio
async def test_get_slots_occupancy_returns_empty_list():
    repository = ReservationRepository()

    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = []

    session = AsyncMock()
    session.execute.return_value = result_mock

    repository._get_session = AsyncMock()
    repository._get_session.return_value.__aenter__.return_value = session

    # Mock get_slot_occupancy
    repository.get_slot_occupancy = AsyncMock()

    result = await repository.get_slots_occupancy()

    assert result == []
    repository.get_slot_occupancy.assert_not_called()

@pytest.mark.asyncio
async def test_get_slots_occupancy_filters_by_date():
    """Only slots on the requested date should be returned."""
    repository = ReservationRepository()

    target_date = date(2026, 12, 15)

    slot1 = SimpleNamespace(id=1)
    slot2 = SimpleNamespace(id=2)

    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = [slot1, slot2]

    session = AsyncMock()
    session.execute.return_value = result_mock

    repository._get_session = AsyncMock()
    repository._get_session.return_value.__aenter__.return_value = session

    repository.get_slot_occupancy = AsyncMock(
        side_effect=[
            {"slot_id": 1, "reserved_seats": 4},
            {"slot_id": 2, "reserved_seats": 6},
        ]
    )

    result = await repository.get_slots_occupancy(target_date)

    # Check that the SQL query contains the requested date filter.
    statement = session.execute.await_args.args[0]
    compiled = statement.compile()

    assert target_date in compiled.params.values()

    # Check that occupancy is retrieved for each returned slot.
    assert len(result) == 2
    repository.get_slot_occupancy.assert_any_await(1)
    repository.get_slot_occupancy.assert_any_await(2)

def test_slot_table_occupied_seats():
    confirmed = ReservationDAO(
        party_size=3,
        status=ReservationStatus.CONFIRMED.value
    )
    cancelled = ReservationDAO(
        party_size=2,
        status=ReservationStatus.CANCELLED.value
    )

    slot_table = SlotTableDAO(
        available_seats=6,
        assignments=[
            ReservationTableAssignmentDAO(
                assigned_seats=3,
                reservation=confirmed
            ),
            ReservationTableAssignmentDAO(
                assigned_seats=2,
                reservation=cancelled
            ),
        ],
    )

    assert slot_table.occupied_seats == 3


def test_slot_table_free_seats():
    confirmed = ReservationDAO(
        party_size=3,
        status=ReservationStatus.CONFIRMED.value
    )

    slot_table = SlotTableDAO(
        available_seats=6,
        assignments=[
            ReservationTableAssignmentDAO(
                assigned_seats=3,
                reservation=confirmed
            ),
        ],
    )

    assert slot_table.free_seats == 3