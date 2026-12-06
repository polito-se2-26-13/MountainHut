"""Unit tests of the cancellation of a booking (MH-08): delete_reservation of the ReservationController,
with the repository and the email replaced, so that only its rules run."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from server.controllers import reservation_controller as rc
from server.models.enum.reservation_status import ReservationStatus
from server.models.error.conflict_error import ConflictError
from server.models.error.forbidden_error import ForbiddenError
from server.models.error.notfound_error import NotFoundError


@pytest.fixture
def confirmed(monkeypatch):
    """The controller with a confirmed booking of hiker 7, whose meal has not started yet"""
    booking = SimpleNamespace(id=1, user_id=7, status=ReservationStatus.CONFIRMED.value, slot=SimpleNamespace())
    controller = rc.ReservationController()
    controller.repo = MagicMock(get_reservation_by_reference=AsyncMock(return_value=(booking, [])),
                                transaction_cancel_reservation=AsyncMock())
    monkeypatch.setattr(rc, "check_time_employee_reservation", lambda slot: True)
    monkeypatch.setattr(rc, "confirm_by_mail", MagicMock())
    return controller, booking


async def refused(controller, error, message, user_id=7):
    """The cancellation is refused with that error, and the booking and the hiker hear nothing of it"""
    with pytest.raises(error, match=message):
        await controller.delete_reservation("MH-TEST-001", user_id)
    controller.repo.transaction_cancel_reservation.assert_not_awaited()
    rc.confirm_by_mail.assert_not_called()


async def test_a_hiker_cancels_their_own_booking_and_gets_the_email(confirmed):
    controller, booking = confirmed

    await controller.delete_reservation("MH-TEST-001", 7)

    controller.repo.get_reservation_by_reference.assert_awaited_once_with("MH-TEST-001")
    controller.repo.transaction_cancel_reservation.assert_awaited_once_with(1)
    rc.confirm_by_mail.assert_called_once_with(booking, None, cancelled=True)


async def test_an_unknown_reference_is_not_found(confirmed):
    controller, _ = confirmed
    controller.repo.get_reservation_by_reference.return_value = (None, [])

    await refused(controller, NotFoundError, "booking reference not found")


async def test_a_hiker_cannot_cancel_the_booking_of_another_hiker(confirmed):
    controller, _ = confirmed

    await refused(controller, ForbiddenError, "another hiker", user_id=99)


async def test_a_booking_already_cancelled_cannot_be_cancelled_again(confirmed):
    controller, booking = confirmed
    booking.status = ReservationStatus.CANCELLED.value

    await refused(controller, ConflictError, "only confirmed bookings can be cancelled")


async def test_a_booking_cannot_be_cancelled_once_its_meal_has_started(confirmed, monkeypatch):
    controller, _ = confirmed
    monkeypatch.setattr(rc, "check_time_employee_reservation", lambda slot: False)

    await refused(controller, ConflictError, "already started")
