"""Integration tests of the Reserve for a hiker story (MH-07): POST /api/reservations/for-hiker,
the booking the hut staff makes for a hiker with an account or for a guest without one.
The booking with a new account is in test_new_hiker_password.py."""
import pytest

from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.user import UserDAO
from test_booking import add_hiker, add_slot
from test_slots import login_as


def book_for(client, headers, slot, party_size=2, **details):
    """The request of the page Reserve for a hiker, by default for a guest without account."""
    return client.post("/api/reservations/for-hiker", json={
        "slot_id": slot,
        "party_size": party_size,
        "hiker_type": "Temporary",
        "contact_name": "Marco Bianchi",
        **details,
    }, headers=headers)


def for_the_hiker(hiker):
    """The hiker chosen in the search of the page."""
    return {"hiker_type": "Present", "user_info": {"id": hiker}}


@pytest.mark.parametrize("role", ["Employee", "Warden"])
def test_the_staff_books_for_a_hiker_with_an_account(client, db, role):
    hiker = add_hiker(db)

    response = book_for(client, login_as(db, role), add_slot(db, [6]), **for_the_hiker(hiker))

    assert response.status_code == 201
    booking = response.json()
    assert (booking["user_id"], booking["party_size"], booking["generated_password"]) == (hiker, 2, None)
    saved = db.get(ReservationDAO, booking["id"])
    # without another address the confirmation goes to the email of the account
    assert (saved.user_id, saved.contact_email) == (hiker, "anna@example.com")


def test_the_staff_books_for_a_guest_without_account_or_email(client, db):
    employee = login_as(db, "Employee")
    users = db.query(UserDAO).count()

    response = book_for(client, employee, add_slot(db, [6]), contact_phone="+393401112233")

    assert response.status_code == 201
    saved = db.get(ReservationDAO, response.json()["id"])
    assert (saved.user_id, saved.contact_name, saved.contact_email) == (None, "Marco Bianchi", None)
    assert db.query(UserDAO).count() == users


def test_the_confirmation_is_mailed_only_to_who_has_an_email(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_booking_confirmation_email",
        lambda mail: sent.append(mail) or {"status": "SENT"},
    )
    employee = login_as(db, "Employee")
    slot = add_slot(db, [6])

    booking = book_for(client, employee, slot, **for_the_hiker(add_hiker(db))).json()
    book_for(client, employee, slot)

    assert [(mail.booking_reference, mail.contact_email) for mail in sent] == [(booking["booking_reference"], "anna@example.com")]


def test_the_staff_books_until_the_meal_starts_without_the_two_hours_of_the_hikers(client, db):
    employee = login_as(db, "Employee")

    assert book_for(client, employee, add_slot(db, [4], hours_ahead=1)).status_code == 201
    assert book_for(client, employee, add_slot(db, [4], hours_ahead=-1)).status_code == 409


@pytest.mark.parametrize("seats, status, party_size", [([6], "CLOSED", 2), ([2], "OPEN", 3)])
def test_a_closed_slot_or_one_without_enough_seats_is_refused(client, db, seats, status, party_size):
    response = book_for(client, login_as(db, "Employee"), add_slot(db, seats, status=status), party_size)

    assert response.status_code == 409
    assert db.query(ReservationDAO).count() == 0


def test_a_hiker_with_an_account_is_booked_once_in_a_slot(client, db):
    employee = login_as(db, "Employee")
    hiker = for_the_hiker(add_hiker(db))
    slot = add_slot(db, [6])

    assert book_for(client, employee, slot, **hiker).status_code == 201
    assert book_for(client, employee, slot, **hiker).status_code == 409
    assert db.query(ReservationDAO).count() == 1


def test_only_a_hiker_of_the_hut_can_be_chosen(client, db):
    employee = login_as(db, "Employee")
    staff = db.query(UserDAO).filter_by(role="Employee").one().id
    slot = add_slot(db, [6])

    assert book_for(client, employee, slot, **for_the_hiker(staff)).status_code == 404
    assert book_for(client, employee, slot, **for_the_hiker(999)).status_code == 404
    # a hiker with an account is chosen in the search, so the id is required
    assert book_for(client, employee, slot, hiker_type="Present").status_code == 422
    assert db.query(ReservationDAO).count() == 0


@pytest.mark.parametrize("role, status", [("Hiker", 403), (None, 401)])
def test_only_the_staff_books_for_a_hiker(client, db, role, status):
    headers = login_as(db, role) if role else {}

    assert book_for(client, headers, add_slot(db, [6])).status_code == status
    assert db.query(ReservationDAO).count() == 0
