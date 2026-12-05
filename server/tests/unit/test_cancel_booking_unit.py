import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from server.controllers import reservation_controller as rc


@pytest.fixture
def setup_controller(monkeypatch):
    controller = rc.ReservationController()
    controller.repo = MagicMock()

    reservation = SimpleNamespace(
        id=1,
        user_id=7,
        status=rc.ReservationStatus.CONFIRMED.value,
        slot=MagicMock()
    )

    controller.repo.get_reservation_by_reference = AsyncMock(
        return_value=(reservation, None)
    )
    controller.repo.transaction_cancel_reservation = AsyncMock()

    monkeypatch.setattr(
        rc,
        "confirm_by_mail",
        MagicMock()
    )

    monkeypatch.setattr(
        rc,
        "check_time_employee_reservation",
        lambda slot: True
    )

    return controller, reservation


@pytest.mark.asyncio
async def test_hiker_can_cancel_own_booking(setup_controller):
    controller, reservation = setup_controller

    await controller.delete_reservation(
        reference="REF123",
        user_id=7
    )

    controller.repo.transaction_cancel_reservation.assert_awaited_once_with(1)


@pytest.mark.asyncio
async def test_cancel_booking_not_found(setup_controller):
    controller, reservation = setup_controller

    controller.repo.get_reservation_by_reference.return_value = (None, None)

    with pytest.raises(rc.NotFoundError):
        await controller.delete_reservation("REF123", user_id=7)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()


@pytest.mark.asyncio
async def test_hiker_cannot_cancel_another_hikers_booking(setup_controller):
    controller, reservation = setup_controller

    with pytest.raises(rc.ForbiddenError):
        await controller.delete_reservation("REF123", user_id=99)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()


@pytest.mark.asyncio
async def test_already_cancelled_booking_cannot_be_cancelled_again(setup_controller):
    controller, reservation = setup_controller

    reservation.status = "CANCELLED"

    with pytest.raises(rc.ConflictError):
        await controller.delete_reservation("REF123", user_id=7)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()


@pytest.mark.asyncio
async def test_booking_cannot_be_cancelled_after_meal_started(
    setup_controller, monkeypatch
):
    controller, reservation = setup_controller

    monkeypatch.setattr(
        rc,
        "check_time_employee_reservation",
        lambda slot: False
    )

    with pytest.raises(rc.ConflictError):
        await controller.delete_reservation("REF123", user_id=7)

    controller.repo.transaction_cancel_reservation.assert_not_awaited()