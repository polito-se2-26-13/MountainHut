"""Unit tests for the employee booking time rule (MH-07)."""

from datetime import datetime, date, time
from zoneinfo import ZoneInfo
from types import SimpleNamespace

import pytest

from server.service import booking_service


ROME = ZoneInfo("Europe/Rome")


class FrozenDateTime(datetime):
    """Provide a fixed current time for deterministic tests."""

    fixed_now = None

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls.fixed_now.replace(tzinfo=None)
        return cls.fixed_now.astimezone(tz)


@pytest.fixture
def slot():
    """Create a slot starting at 12:00 on a fixed date."""
    return SimpleNamespace(
        date=date(2030, 6, 15),
        start_time=time(12, 0)
    )


def set_current_time(monkeypatch, current_time):
    """Replace datetime.now() used by booking_service."""
    FrozenDateTime.fixed_now = current_time
    monkeypatch.setattr(
        booking_service,
        "datetime",
        FrozenDateTime
    )


def test_employee_can_book_before_slot_starts(monkeypatch, slot):
    """A booking is allowed when the slot has not started yet."""
    set_current_time(
        monkeypatch,
        datetime(2030, 6, 15, 11, 0, tzinfo=ROME)
    )

    assert booking_service.check_time_employee_reservation(slot) is True


def test_employee_can_book_less_than_two_hours_before_slot(
    monkeypatch, slot
):
    """Employees do not have to follow the normal two-hour rule."""
    set_current_time(
        monkeypatch,
        datetime(2030, 6, 15, 11, 30, tzinfo=ROME)
    )

    assert booking_service.check_time_employee_reservation(slot) is True


def test_employee_cannot_book_exactly_when_slot_starts(
    monkeypatch, slot
):
    """A booking is rejected at the exact slot start time."""
    set_current_time(
        monkeypatch,
        datetime(2030, 6, 15, 12, 0, tzinfo=ROME)
    )

    assert booking_service.check_time_employee_reservation(slot) is False


def test_employee_cannot_book_after_slot_has_started(
    monkeypatch, slot
):
    """A booking is rejected after the slot has started."""
    set_current_time(
        monkeypatch,
        datetime(2030, 6, 15, 12, 30, tzinfo=ROME)
    )

    assert booking_service.check_time_employee_reservation(slot) is False