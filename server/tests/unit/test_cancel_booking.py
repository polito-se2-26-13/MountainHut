import pytest
from types import SimpleNamespace
from datetime import date, time, timedelta

from server.controllers.reservation_controller import (
    validate_reservation_cancellation
)
from server.models.enum.reservation_status import ReservationStatus
from server.models.error.notfound_error import NotFoundError
from server.models.error.forbidden_error import ForbiddenError
from server.models.error.conflict_error import ConflictError


def make_reservation(
    user_id=10,
    status=ReservationStatus.CONFIRMED.value,
    slot_date=None
):
    if slot_date is None:
        slot_date = date.today() + timedelta(days=1)

    return SimpleNamespace(
        id=1,
        user_id=user_id,
        status=status,
        slot=SimpleNamespace(
            date=slot_date,
            start_time=time(12, 0)
        )
    )


def test_hiker_can_cancel_own_booking():
    reservation = make_reservation(user_id=10)

    validate_reservation_cancellation(reservation, user_id=10)


def test_cancel_booking_not_found():
    with pytest.raises(NotFoundError):
        validate_reservation_cancellation(None, user_id=10)


def test_hiker_cannot_cancel_another_hikers_booking():
    reservation = make_reservation(user_id=20)

    with pytest.raises(ForbiddenError):
        validate_reservation_cancellation(reservation, user_id=10)


def test_already_cancelled_booking_cannot_be_cancelled_again():
    reservation = make_reservation(
        user_id=10,
        status=ReservationStatus.CANCELLED.value
    )

    with pytest.raises(ConflictError):
        validate_reservation_cancellation(reservation, user_id=10)


def test_booking_cannot_be_cancelled_after_meal_started():
    reservation = make_reservation(
        slot_date=date.today() - timedelta(days=1)
    )

    with pytest.raises(ConflictError):
        validate_reservation_cancellation(reservation, user_id=10)
