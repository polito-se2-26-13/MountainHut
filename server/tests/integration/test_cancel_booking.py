"""Integration tests of MH-08, cancel a booking: DELETE /api/reservations/reference/{reference}.
A booking can be cancelled at any time (PO issue #8) until its meal starts (PO issue #60).
The cancelled booking stays in the history of the hiker, with status CANCELLED, and its seats are free again."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import TOKENS, add_hiker, add_slot, book
from test_change_booking import change
from test_slots import login_as, slot as slot_body


def cancel(client, hiker, booking):
    return client.delete(f"/api/reservations/reference/{booking['booking_reference']}", headers=TOKENS[hiker])


def move_slot(db, slot, minutes_from_now):
    """Moves the start of a booked slot, as the clock would: a booking cannot be made for a slot that is about to start."""
    start = datetime.now(ZoneInfo("Europe/Rome")).replace(microsecond=0, tzinfo=None) + timedelta(minutes=minutes_from_now)
    moved = db.get(TimeSlotDAO, slot)
    moved.date, moved.start_time = start.date(), start.time()
    db.commit()


def test_a_booking_can_be_cancelled_until_its_meal_starts(client, db):
    # no 48 hours as for a change (MH-06) and no 2 hours as for a booking: half an hour before the meal is still in time
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=30)
    booking = book(client, anna, slot, 2).json()
    move_slot(db, slot, 30)

    assert cancel(client, anna, booking).status_code == 204
    db.expire_all()
    assert db.query(ReservationDAO).filter_by(booking_reference=booking["booking_reference"]).one().status == "CANCELLED"


def test_a_booking_cannot_be_cancelled_once_its_meal_has_started(client, db):
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=30)
    booking = book(client, anna, slot, 2).json()
    move_slot(db, slot, -10)

    response = cancel(client, anna, booking)

    assert response.status_code == 409 and "already started" in response.json()["message"]
    db.expire_all()
    assert db.query(ReservationDAO).filter_by(booking_reference=booking["booking_reference"]).one().status == "CONFIRMED"


def history(client, hiker):
    return [(b["booking_reference"], b["status"]) for b in client.get("/api/reservations/user", headers=TOKENS[hiker]).json()]


def test_a_cancelled_booking_stays_in_the_history_and_gives_its_seats_back(client, db):
    anna = add_hiker(db)
    slot = add_slot(db, [4], hours_ahead=30)
    booking = book(client, anna, slot, 4).json()

    assert cancel(client, anna, booking).status_code == 204

    assert history(client, anna) == [(booking["booking_reference"], "CANCELLED")]
    # the whole table is free again for another hiker
    marco = add_hiker(db, "marco@example.com")
    assert book(client, marco, slot, 4).status_code == 201


def test_a_booking_cannot_be_cancelled_twice(client, db):
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=30)
    booking = book(client, anna, slot, 2).json()
    cancel(client, anna, booking)

    response = cancel(client, anna, booking)

    assert response.status_code == 409 and response.json()["message"] == "only confirmed bookings can be cancelled"


def test_a_cancellation_is_confirmed_by_email(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr("server.controllers.reservation_controller.send_booking_confirmation_email",
                        lambda mail: sent.append(mail) or {"status": "SENT"})
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=30), 2).json()

    cancel(client, anna, booking)

    # the first mail is the one of the booking
    assert [(mail.booking_reference, mail.cancelled) for mail in sent] == [
        (booking["booking_reference"], False), (booking["booking_reference"], True)]


def test_a_cancellation_leaves_the_other_bookings_of_the_slot_as_they_are(client, db):
    anna, marco = add_hiker(db), add_hiker(db, "marco@example.com")
    slot = add_slot(db, [6], hours_ahead=30)
    booking = book(client, anna, slot, 2).json()
    kept = book(client, marco, slot, 3).json()

    cancel(client, anna, booking)

    assert history(client, marco) == [(kept["booking_reference"], "CONFIRMED")]
    # the table of 6 shared by the two parties gives back only the 2 seats of Anna
    assert client.get(f"/api/slots/{slot}/availability").json()["remaining_seats"] == 3


def test_a_hiker_cannot_cancel_the_booking_of_another_hiker(client, db):
    anna, marco = add_hiker(db), add_hiker(db, "marco@example.com")
    booking = book(client, anna, add_slot(db, [6], hours_ahead=30), 2).json()

    assert cancel(client, marco, booking).status_code == 403
    assert history(client, anna) == [(booking["booking_reference"], "CONFIRMED")]


def test_an_unknown_reference_cannot_be_cancelled(client, db):
    response = cancel(client, add_hiker(db), {"booking_reference": "MH-20300101-NONE1"})

    assert response.status_code == 404


@pytest.mark.parametrize("role, status", [(None, 401), ("Employee", 403), ("Warden", 403)])
def test_only_the_hiker_of_the_booking_can_cancel_it(client, db, role, status):
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=30), 2).json()

    response = client.delete(f"/api/reservations/reference/{booking['booking_reference']}",
                             headers=login_as(db, role) if role else {})

    assert response.status_code == status
    assert history(client, anna) == [(booking["booking_reference"], "CONFIRMED")]


def test_a_hiker_can_book_again_the_slot_of_a_cancelled_booking(client, db):
    # one booking per hiker and slot: the cancelled one gives its place to the new one
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=30)
    cancel(client, anna, book(client, anna, slot, 2).json())

    again = book(client, anna, slot, 3)

    assert again.status_code == 201
    assert history(client, anna) == [(again.json()["booking_reference"], "CONFIRMED")]


def test_a_booking_can_be_moved_to_the_slot_of_a_cancelled_booking(client, db):
    anna = add_hiker(db)
    first, second = add_slot(db, [6], hours_ahead=72), add_slot(db, [6], hours_ahead=96)
    cancel(client, anna, book(client, anna, first, 2).json())
    booking = book(client, anna, second, 2).json()

    response = change(client, anna, booking, slot_id=first)

    assert response.status_code == 200
    assert history(client, anna) == [(booking["booking_reference"], "CONFIRMED")]


def test_a_cancelled_booking_does_not_stop_the_copy_of_its_week(client, db):
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=24 * 8)
    cancel(client, anna, book(client, anna, slot, 2).json())
    day = db.get(TimeSlotDAO, slot).date.isoformat()

    response = client.post("/api/slots/copy-week", json=[slot_body([("C1", 4)], day=day)], headers=login_as(db, "Employee"))

    assert response.status_code == 201
