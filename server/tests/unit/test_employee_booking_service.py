
"""Unit tests for staff booking service (MH-07)."""

from datetime import date, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from server.controllers import reservation_controller as rc
from server.models.DTO.reservation_dto import ReservationHikerCreate
from server.models.enum.hiker_type import HikerType
from server.models.enum.slot_status import SlotStatus
from server.models.enum.user_type import UserType
from server.models.error.conflict_error import ConflictError


# Test helpers
def build_reservation(hiker_type, user_info=None, party_size=2):
    """
    Build a ReservationHikerCreate object.

    model_construct is used here because these are unit tests
    of the controller workflow, not DTO validation tests.
    """
    return ReservationHikerCreate.model_construct(
        slot_id=1,
        party_size=party_size,
        hiker_type=hiker_type,
        contact_name="Alice Walker",
        contact_email="alice@example.com",
        contact_phone="+393401112233",
        special_requirements=[],
        user_info=user_info
    )


def build_new_hiker_info():
    """Return valid information for creating a new hiker."""
    return SimpleNamespace(
        email="alice@example.com",
        firstName="Alice",
        lastName="Walker",
        phone="+393401112233",
        emergencyContact=None
    )


def build_slot(free_seats=10):
    """Create a mocked available time slot."""
    table_info = SimpleNamespace(capacity=10)

    table = SimpleNamespace(
        free_seats=free_seats,
        is_available=True,
        table=table_info
    )

    return SimpleNamespace(
        id=1,
        status=SlotStatus.OPEN,
        slot_tables=[table],
        date=date(2030, 6, 15),
        start_time=time(12, 0),
        end_time=time(13, 0)
    )


@pytest.fixture
def setup_controller(monkeypatch):
    controller = rc.ReservationController()
    controller.repo = MagicMock()

    slot = build_slot()

    # Mock the external user controller
    user_controller = MagicMock()
    user_controller.create_user = AsyncMock()
    user_controller.get_user = AsyncMock()
    user_controller.delete_user = AsyncMock()

    monkeypatch.setattr(
        rc,
        "UserController",
        MagicMock(return_value=user_controller)
    )

    # Mock database slot retrieval
    controller.repo.get_time_slot = AsyncMock(
        return_value=slot
    )

    # Mock existing reservation lookup
    controller.repo.get_reservation_confirmed = AsyncMock(
        return_value=None
    )

    # Mock database reservation creation
    async def fake_transaction_add_reservation(
        reservation, table_allocations
    ):
        saved_reservation = SimpleNamespace(
            id=1,
            booking_reference="MH-TEST-001",
            user_id=reservation.user_id,
            slot_id=reservation.slot_id,
            slot=slot,
            party_size=reservation.party_size,
            requirements=reservation.special_requirements,
            contact_name=reservation.contact_name,
            contact_email=reservation.contact_email,
            contact_phone=reservation.contact_phone,
            status="Confirmed"
        )
        return saved_reservation, []

    controller.repo.transaction_add_reservation = AsyncMock(
        side_effect=fake_transaction_add_reservation
    )

    # Mock email notifications
    monkeypatch.setattr(
        rc, "confirm_by_mail", MagicMock()
    )
    monkeypatch.setattr(
        rc, "information_email", MagicMock()
    )

    return controller, slot, user_controller


# NEW HIKER
@pytest.mark.asyncio
async def test_staff_can_book_for_new_hiker(setup_controller):
    """A new hiker gets an account and a generated password."""

    controller, slot, user_controller = setup_controller

    user_controller.create_user.return_value = SimpleNamespace(
        id=10
    )

    reservation = build_reservation(
        HikerType.NEW,
        user_info=build_new_hiker_info()
    )

    result = await controller.create_reservation_for_hiker(
        reservation
    )

    assert result.user_id == 10
    assert result.generated_password is not None
    assert len(result.generated_password) >= 8

    user_controller.create_user.assert_awaited_once()
    controller.repo.get_time_slot.assert_awaited_once_with(1)
    controller.repo.transaction_add_reservation.assert_awaited_once()

    rc.information_email.assert_called_once()


# PRESENT HIKER
@pytest.mark.asyncio
async def test_staff_can_book_for_existing_hiker(setup_controller):
    """An existing hiker can be selected for a staff booking."""

    controller, slot, user_controller = setup_controller

    user_controller.get_user.return_value = SimpleNamespace(
        id=7,
        role=UserType.HIKER,
        email="alice@example.com"
    )

    reservation = build_reservation(
        HikerType.PRESENT,
        user_info=SimpleNamespace(
            id=7,
            email=None
        )
    )

    result = await controller.create_reservation_for_hiker(
        reservation
    )

    assert result.user_id == 7
    assert result.generated_password is None

    user_controller.get_user.assert_awaited_once_with(7)
    controller.repo.get_time_slot.assert_awaited_once_with(1)
    controller.repo.transaction_add_reservation.assert_awaited_once()

    rc.information_email.assert_not_called()


# TEMPORARY HIKER
@pytest.mark.asyncio
async def test_staff_can_book_for_temporary_hiker(setup_controller):
    """A temporary hiker can book without creating an account."""

    controller, slot, user_controller = setup_controller

    reservation = build_reservation(
        HikerType.TEMPORARY
    )

    result = await controller.create_reservation_for_hiker(
        reservation
    )

    assert result.user_id is None
    assert result.generated_password is None

    user_controller.create_user.assert_not_awaited()
    user_controller.get_user.assert_not_awaited()

    controller.repo.get_time_slot.assert_awaited_once_with(1)
    controller.repo.transaction_add_reservation.assert_awaited_once()


# EMPLOYEE TIME RULE
@pytest.mark.asyncio
async def test_staff_booking_skips_two_hour_rule(
    setup_controller,
    monkeypatch
):
    """Staff bookings skip the two-hour booking restriction."""

    controller, slot, user_controller = setup_controller

    validate_two_hour = MagicMock()

    monkeypatch.setattr(
        rc,
        "validate_two_hour_rule",
        validate_two_hour
    )

    reservation = build_reservation(
        HikerType.TEMPORARY
    )

    await controller.create_reservation_for_hiker(
        reservation
    )

    validate_two_hour.assert_not_called()
    controller.repo.get_time_slot.assert_awaited_once_with(1)


# BOOKING TIME RULE
@pytest.mark.asyncio
async def test_booking_is_rejected_if_slot_has_started(
    setup_controller,
    monkeypatch
):
    """A staff booking is rejected after the slot has started."""

    controller, slot, user_controller = setup_controller

    monkeypatch.setattr(
        rc,
        "check_time_employee_reservation",
        MagicMock(return_value=False)
    )

    reservation = build_reservation(
        HikerType.TEMPORARY
    )

    with pytest.raises(
        ConflictError,
        match="time slot has already started"
    ):
        await controller.create_reservation_for_hiker(
            reservation
        )

    controller.repo.transaction_add_reservation.assert_not_awaited()


# CAPACITY RULE
@pytest.mark.asyncio
async def test_booking_is_rejected_when_capacity_is_insufficient(
    setup_controller
):
    """A booking cannot exceed the remaining free seats."""

    controller, slot, user_controller = setup_controller

    slot.slot_tables[0].free_seats = 1

    reservation = build_reservation(
        HikerType.TEMPORARY,
        party_size=2
    )

    with pytest.raises(
        ConflictError,
        match="Not enough seats available"
    ):
        await controller.create_reservation_for_hiker(
            reservation
        )

    controller.repo.transaction_add_reservation.assert_not_awaited()


# CLEANUP NEW ACCOUNT
@pytest.mark.asyncio
async def test_new_hiker_account_is_deleted_if_booking_fails(
    setup_controller
):
    """
    If reservation creation fails after creating a new account,
    the newly created account must be deleted.
    """

    controller, slot, user_controller = setup_controller

    user_controller.create_user.return_value = SimpleNamespace(
        id=10
    )

    controller.repo.transaction_add_reservation.side_effect = (
        RuntimeError("Database error")
    )

    reservation = build_reservation(
        HikerType.NEW,
        user_info=build_new_hiker_info()
    )

    with pytest.raises(
        RuntimeError,
        match="Database error"
    ):
        await controller.create_reservation_for_hiker(
            reservation
        )

    user_controller.create_user.assert_awaited_once()
    user_controller.delete_user.assert_awaited_once_with(10)


# SLOT CHECK HELPER
@pytest.mark.asyncio
async def test_slot_check_rejects_missing_slot():
    """A staff booking cannot use a slot that does not exist."""

    controller = rc.ReservationController()
    controller.repo = MagicMock()
    controller.repo.get_time_slot = AsyncMock(
        return_value=None
    )

    from server.models.error.notfound_error import NotFoundError

    with pytest.raises(NotFoundError):
        await controller._check_slot_for_booking(
            False, 1, None
        )


@pytest.mark.asyncio
async def test_slot_check_rejects_closed_slot():
    """A staff booking cannot use a closed slot."""

    controller = rc.ReservationController()

    closed_slot = SimpleNamespace(
        status="Closed"
    )

    controller.repo = MagicMock()
    controller.repo.get_time_slot = AsyncMock(
        return_value=closed_slot
    )

    with pytest.raises(
        ConflictError,
        match="time slot is not open"
    ):
        await controller._check_slot_for_booking(
            False, 1, None
        )
