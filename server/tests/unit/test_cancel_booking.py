import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from server.controllers.reservation_controller import ReservationController
from server.models.enum.reservation_status import ReservationStatus
from server.models.error.notfound_error import NotFoundError
from server.models.error.forbidden_error import ForbiddenError
from server.models.error.conflict_error import ConflictError
from datetime import date, time, timedelta

@pytest.fixture
def setup_controller(monkeypatch):
    controller = ReservationController()
    controller.repo = MagicMock()
    controller.repo.get_reservation_by_reference = AsyncMock()
    controller.repo.transaction_cancel_reservation = AsyncMock()

    monkeypatch.setattr(
        "server.controllers.reservation_controller.confirm_by_mail",
        MagicMock()
    )

    return controller


@pytest.mark.asyncio
async def test_hiker_can_cancel_own_booking(setup_controller):
    controller = setup_controller

    reservation = SimpleNamespace(
        id=1,
        user_id=10,
        status=ReservationStatus.CONFIRMED.value,
        slot=SimpleNamespace(
            date=date.today() + timedelta(days=1),
            start_time=time(12, 0)
        )
    )

    controller.repo.get_reservation_by_reference.return_value = (
        reservation, []
    )

    await controller.delete_reservation(
        reference="MH-TEST-001",
        user_id=10
    )

    controller.repo.transaction_cancel_reservation.assert_awaited_once_with(1)


@pytest.mark.asyncio
async def test_cancel_booking_not_found(setup_controller):
    controller = setup_controller

    controller.repo.get_reservation_by_reference.return_value = (None, [])

    with pytest.raises(NotFoundError):
        await controller.delete_reservation("UNKNOWN", 10)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()


@pytest.mark.asyncio
async def test_hiker_cannot_cancel_another_hikers_booking(setup_controller):
    controller = setup_controller

    reservation = SimpleNamespace(
        id=1,
        user_id=20,
        status=ReservationStatus.CONFIRMED.value,
        slot=SimpleNamespace()
    )

    controller.repo.get_reservation_by_reference.return_value = (
        reservation, []
    )

    with pytest.raises(ForbiddenError):
        await controller.delete_reservation("MH-TEST-001", 10)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()


@pytest.mark.asyncio
async def test_already_cancelled_booking_cannot_be_cancelled_again(setup_controller):
    controller = setup_controller

    reservation = SimpleNamespace(
        id=1,
        user_id=10,
        status="CANCELLED",
        slot=SimpleNamespace()
    )

    controller.repo.get_reservation_by_reference.return_value = (
        reservation, []
    )

    with pytest.raises(ConflictError):
        await controller.delete_reservation("MH-TEST-001", 10)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()
