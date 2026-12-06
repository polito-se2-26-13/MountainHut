"""Unit tests of the time rule of the staff booking (MH-07): the staff books until the slot starts,
without the two hours of the hikers (PO #35), in Italian time whatever the clock of the server."""
from datetime import date, datetime, time, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from server.service import booking_service

ROME = ZoneInfo("Europe/Rome")
# a lunch at 12:00 in Italy
SLOT = SimpleNamespace(date=date(2030, 6, 15), start_time=time(12, 0))


@pytest.mark.parametrize("now, allowed", [
    (datetime(2030, 6, 14, 23, 0, tzinfo=ROME), True),
    # one minute before is still in time: the two hours of the hikers do not count for the staff
    (datetime(2030, 6, 15, 11, 59, tzinfo=ROME), True),
    (datetime(2030, 6, 15, 12, 0, tzinfo=ROME), False),
    # 10:30 on a server that runs on UTC, as the GitHub machine does, is 12:30 in Italy
    (datetime(2030, 6, 15, 10, 30, tzinfo=timezone.utc), False),
])
def test_the_staff_books_until_the_slot_starts(monkeypatch, now, allowed):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    monkeypatch.setattr(booking_service, "datetime", Clock)

    assert booking_service.check_time_employee_reservation(SLOT) is allowed
