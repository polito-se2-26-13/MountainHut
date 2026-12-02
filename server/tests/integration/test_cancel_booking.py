"""Integration tests of MH-08, cancel a booking: DELETE /api/reservations/reference/{reference}.
A booking can be cancelled at any time (PO issue #8) until its meal starts (PO issue #60)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import TOKENS, add_hiker, add_slot, book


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
    assert db.query(ReservationDAO).filter_by(booking_reference=booking["booking_reference"]).count() == 0


def test_a_booking_cannot_be_cancelled_once_its_meal_has_started(client, db):
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=30)
    booking = book(client, anna, slot, 2).json()
    move_slot(db, slot, -10)

    response = cancel(client, anna, booking)

    assert response.status_code == 409 and "already started" in response.json()["message"]
    assert db.query(ReservationDAO).filter_by(booking_reference=booking["booking_reference"]).count() == 1
