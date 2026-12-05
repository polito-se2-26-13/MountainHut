from datetime import timedelta

from test_booking import TOKENS, add_hiker, add_slot, book

from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO


def test_hiker_can_cancel_own_booking(client, db, monkeypatch):
    """A hiker can cancel their own confirmed booking."""

    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_booking_confirmation_email",
        lambda mail: {"status": "SENT"},
    )

    hiker = add_hiker(db)
    slot = add_slot(db, [6])

    booking_response = book(client, hiker, slot, 2)
    assert booking_response.status_code == 201

    booking = booking_response.json()
    reference = booking["booking_reference"]

    response = client.delete(
        f"/api/reservations/reference/{reference}",
        headers=TOKENS[hiker],
    )

    assert response.status_code in (200, 204)

    saved = db.get(ReservationDAO, booking["id"])
    db.refresh(saved)

    assert saved.status == "CANCELLED"

def test_hiker_cannot_cancel_another_hikers_booking(
    client, db, monkeypatch
):
    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_booking_confirmation_email",
        lambda mail: {"status": "SENT"},
    )

    owner = add_hiker(db)
    another_hiker = add_hiker(db, "another@example.com")
    slot = add_slot(db, [6])

    booking = book(client, owner, slot, 2).json()

    response = client.delete(
        f"/api/reservations/reference/{booking['booking_reference']}",
        headers=TOKENS[another_hiker],
    )

    assert response.status_code == 403


def test_cancel_nonexistent_booking(client, db):
    hiker = add_hiker(db)

    response = client.delete(
        "/api/reservations/reference/UNKNOWN",
        headers=TOKENS[hiker],
    )

    assert response.status_code == 404


def test_cancel_booking_without_authentication(client, db):
    response = client.delete(
        "/api/reservations/reference/UNKNOWN"
    )

    assert response.status_code == 401