"""Integration tests of MH-09, repeat a weekly schedule: POST /api/slots/copy-week replaces the slots and tables
of a week that has not started yet with the ones sent, unless the week has confirmed bookings (MH-130).
That a cancelled booking does not stop the copy is in test_cancel_booking.py."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_hiker, add_slot, book
from test_slots import login_as, slot

TODAY = datetime.now(ZoneInfo("Europe/Rome")).date()
# the first week that can be copied onto
MONDAY = TODAY + timedelta(days=7 - TODAY.weekday())


def day(number):
    """A day of the week of MONDAY, 0 is Monday; -1 is the Sunday before, 7 the Monday after"""
    return (MONDAY + timedelta(days=number)).isoformat()


def copy_week(client, headers, *slots):
    return client.post("/api/slots/copy-week", json=list(slots), headers=headers)


def week(db):
    """Day, start and tables of each slot of the week of MONDAY, in time order"""
    db.expire_all()
    slots = (db.query(TimeSlotDAO).filter(TimeSlotDAO.date.between(MONDAY, MONDAY + timedelta(days=6)))
             .order_by(TimeSlotDAO.date, TimeSlotDAO.start_time))
    return [(s.date.isoformat(), f"{s.start_time:%H:%M}", sorted(st.table.table_number for st in s.slot_tables)) for s in slots]


def test_a_week_is_copied_onto_a_week_without_slots(client, db):
    response = copy_week(client, login_as(db, "Employee"),
                         slot([("T1", 4), ("T2", 2)], day=day(0)),
                         slot([("T1", 4)], day=day(0), start="19:00", end="21:00"),
                         slot([("T1", 4)], day=day(6)))

    assert response.status_code == 201
    assert response.json()["slotAdded"] == 3
    assert week(db) == [(day(0), "12:00", ["T1", "T2"]), (day(0), "19:00", ["T1"]), (day(6), "12:00", ["T1"])]


def test_the_copy_replaces_all_the_slots_of_a_week_without_bookings(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("OLD", 4)], day=day(0), start="10:00", end="11:00"), headers=employee)
    client.post("/api/slots", json=slot([("OLD", 4)], day=day(3)), headers=employee)

    response = copy_week(client, employee, slot([("NEW", 6)], day=day(1)))

    assert response.status_code == 201
    assert week(db) == [(day(1), "12:00", ["NEW"])]


def test_the_copy_leaves_the_weeks_before_and_after_as_they_are(client, db):
    employee = login_as(db, "Employee")
    # the Sunday before at this hour, saved as it is because it may be already in the past, and the Monday after
    before = add_slot(db, [4], hours_ahead=24 * ((MONDAY - TODAY).days - 1))
    after = client.post("/api/slots", json=slot([("T1", 4)], day=day(7)), headers=employee).json()["slotId"]

    assert copy_week(client, employee, slot([("NEW", 6)], day=day(0))).status_code == 201
    assert db.query(TimeSlotDAO).filter(TimeSlotDAO.id.in_([before, after])).count() == 2


def test_a_week_with_a_confirmed_booking_is_not_replaced(client, db):
    employee = login_as(db, "Employee")
    booked = client.post("/api/slots", json=slot([("T1", 4)], day=day(2)), headers=employee).json()["slotId"]
    assert book(client, add_hiker(db), booked, 2).status_code == 201

    response = copy_week(client, employee, slot([("NEW", 6)], day=day(0)))

    assert response.status_code == 409
    assert week(db) == [(day(2), "12:00", ["T1"])]


@pytest.mark.parametrize("slots, status, message", [
    ([], 422, "at least one slot"),
    ([slot([("T1", 4)], day=day(0)), slot([("T1", 4)], day=day(7))], 422, "same week"),
    ([slot([("T1", 4)], day=day(0), start="12:00", end="14:00"), slot([("T2", 4)], day=day(0), start="13:00", end="15:00")],
     409, "overlaps"),
    # the Sunday before is still in the week of today
    ([slot([("T1", 4)], day=day(-1), start="23:00", end="23:30")], 422, "already started"),
])
def test_a_wrong_week_is_refused_and_nothing_is_saved(client, db, slots, status, message):
    response = copy_week(client, login_as(db, "Employee"), *slots)

    assert response.status_code == status
    assert message in response.json()["message"]
    assert db.query(TimeSlotDAO).count() == 0


@pytest.mark.parametrize("role, status", [("Warden", 201), ("Hiker", 403), (None, 401)])
def test_only_the_staff_can_copy_a_week(client, db, role, status):
    response = copy_week(client, login_as(db, role) if role else {}, slot([("T1", 4)], day=day(0)))

    assert response.status_code == status
    assert len(week(db)) == (1 if status == 201 else 0)
