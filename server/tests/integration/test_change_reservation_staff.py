"""Integration tests of MH-13, change a reservation: PUT /api/reservations/reference/{reference}/staff-change.
The hut staff (employee or warden) changes a booking until the start of its slot (PO issue #60): the tables are
assigned again by the usual algorithm, people are rearranged across them, new people join the party and the
requirements are replaced."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.service.email_service import format_booking_email_text
from test_booking import TOKENS, add_hiker, add_slot, book
from test_employee_booking import book_for
from test_slots import login_as


def staff_change(client, staff, booking, **changes):
    """The change sent by the page Manage reservations: the whole booking with the changes, as the send of the
    hiker's change window does."""
    body = {key: booking[key] for key in ("slot_id", "party_size", "special_requirements")}
    return client.put(f"/api/reservations/reference/{booking['booking_reference']}/staff-change",
                      json={**body, **changes}, headers=staff)


def seats_by_table(response):
    """Table number -> assigned seats; the booking response names the list assigned_tables, the staff one
    assignedTables. The entries of the list are snake_case in both."""
    body = response.json()
    tables = body.get("assignedTables", body.get("assigned_tables", []))
    return {table["table_number"]: table["assigned_seats"] for table in tables}


@pytest.mark.parametrize("role", ["Employee", "Warden"])
def test_the_staff_changes_the_party_size(client, db, role):
    staff = login_as(db, role)
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()

    response = staff_change(client, staff, booking, party_size=5)

    assert response.status_code == 200
    assert response.json()["partySize"] == 5
    assert sum(seats_by_table(response).values()) == 5
    assert db.get(ReservationDAO, booking["id"]).party_size == 5


def test_new_people_join_the_party_on_its_own_table(client, db):
    # its own seats are given back first: 3 on the only table of 6, then 6
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=72)
    booking = book(client, anna, slot, 3).json()

    response = staff_change(client, staff, booking, party_size=6)

    assert response.status_code == 200
    assert seats_by_table(response) == {f"{slot}-1": 6}


def test_people_are_rearranged_on_another_table_when_the_party_grows(client, db):
    # 3 on the smallest table that fits (the one of 4); 5 no longer fits there, so the party moves
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    slot = add_slot(db, [4, 6], hours_ahead=72)
    created = book(client, anna, slot, 3)
    assert seats_by_table(created) == {f"{slot}-1": 3}

    response = staff_change(client, staff, created.json(), party_size=5)

    assert response.status_code == 200
    assert seats_by_table(response) == {f"{slot}-2": 5}


def test_the_staff_adds_and_then_replaces_the_requirements(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()

    gluten = [{"has_allergy": True, "description": "1 gluten allergy"}]
    added = staff_change(client, staff, booking, special_requirements=gluten)

    assert added.status_code == 200
    assert [(r["description"], r["has_allergy"]) for r in added.json()["specialRequirements"]] == [
        ("1 gluten allergy", True)
    ]

    vegan = [{"has_allergy": False, "description": "1 vegan menu"}]
    replaced = staff_change(client, staff, booking, special_requirements=vegan)

    assert [(r["description"], r["has_allergy"]) for r in replaced.json()["specialRequirements"]] == [
        ("1 vegan menu", False)
    ]


def test_a_booking_moved_to_another_slot_gives_its_seats_back(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    old, new = add_slot(db, [6], hours_ahead=72), add_slot(db, [6], hours_ahead=200)
    booking = book(client, anna, old, 3).json()

    response = staff_change(client, staff, booking, slot_id=new)

    assert response.status_code == 200
    assert response.json()["slot"]["slotId"] == new
    assert client.get(f"/api/slots/{old}/availability").json()["remaining_seats"] == 6
    assert client.get(f"/api/slots/{new}/availability").json()["reserved_seats"] == 3


def test_the_staff_changes_a_booking_less_than_48_hours_before_its_slot(client, db):
    # The 48 hours of MH-06 stop the hiker, not the hut staff: 
    # the staff can still change the booking until its slot starts
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=5), 2).json()

    response = staff_change(client, staff, booking, party_size=3)

    assert response.status_code == 200
    assert response.json()["partySize"] == 3


def test_the_staff_cannot_change_after_the_slot_has_started(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    slot = add_slot(db, [6], hours_ahead=72)
    booking = book(client, anna, slot, 2).json()
    # the meal has just started, one minute ago
    started = datetime.now(ZoneInfo("Europe/Rome")) - timedelta(minutes=1)
    db.query(TimeSlotDAO).filter_by(id=slot).update({"date": started.date(), "start_time": started.time()})
    db.commit()

    response = staff_change(client, staff, booking, party_size=3)

    assert response.status_code == 409
    assert "before the start of the slot" in response.json()["message"]
    assert db.get(ReservationDAO, booking["id"]).party_size == 2


def test_only_a_confirmed_booking_can_be_changed(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()
    db.query(ReservationDAO).filter_by(id=booking["id"]).update({"status": "CANCELLED"})
    db.commit()

    response = staff_change(client, staff, booking, party_size=3)

    assert response.status_code == 409
    assert "only confirmed" in response.json()["message"]


def test_a_party_that_no_longer_fits_the_slot_keeps_its_booking(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    slot = add_slot(db, [4], hours_ahead=72)
    booking = book(client, anna, slot, 3).json()

    response = staff_change(client, staff, booking, party_size=5)

    assert response.status_code == 409
    assert db.get(ReservationDAO, booking["id"]).party_size == 3
    assert client.get(f"/api/slots/{slot}/availability").json()["reserved_seats"] == 3


def test_a_booking_moved_to_a_full_slot_is_refused_and_keeps_its_own(client, db):
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    other = add_hiker(db, email="other@example.com")
    full = add_slot(db, [4], hours_ahead=200)
    book(client, other, full, 4)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()

    response = staff_change(client, staff, booking, slot_id=full)

    assert response.status_code == 409
    assert "Not enough seats" in response.json()["message"]
    assert db.get(ReservationDAO, booking["id"]).slot_id == booking["slot_id"]


def test_a_change_is_confirmed_by_email_with_the_new_details(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_booking_confirmation_email",
        lambda mail: sent.append(mail) or {"status": "SENT"},
    )
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()
    sent.clear()  # only the mail of the change is under test, not the one of the booking

    response = staff_change(client, staff, booking, party_size=4,
                            special_requirements=[{"has_allergy": True, "description": "1 gluten allergy"}])

    assert response.status_code == 200
    assert len(sent) == 1
    assert sent[0].contact_email == "anna@example.com"
    assert sent[0].changed is True
    assert "4 guests" in format_booking_email_text(sent[0])


def test_no_email_is_sent_when_the_change_leaves_the_booking_as_it_was(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_booking_confirmation_email",
        lambda mail: sent.append(mail) or {"status": "SENT"},
    )
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()
    sent.clear()

    response = staff_change(client, staff, booking)

    assert response.status_code == 200
    assert sent == []


def test_the_staff_changes_a_booking_of_a_guest_without_account(client, db):
    staff = login_as(db, "Employee")
    booking = book_for(client, staff, add_slot(db, [6], hours_ahead=72), 2).json()

    response = staff_change(client, staff, booking, party_size=5)

    assert response.status_code == 200
    assert response.json()["partySize"] == 5
    assert db.get(ReservationDAO, booking["id"]).party_size == 5


def test_the_staff_change_is_only_for_the_hut_staff(client, db):
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()
    body = {"slot_id": booking["slot_id"], "party_size": 3, "special_requirements": []}
    url = f"/api/reservations/reference/{booking['booking_reference']}/staff-change"

    assert client.put(url, json=body).status_code == 401
    assert client.put(url, json=body, headers=TOKENS[anna]).status_code == 403
    assert db.get(ReservationDAO, booking["id"]).party_size == 2


def test_an_unknown_reference_is_not_found(client, db):
    response = client.put("/api/reservations/reference/MH-NOPE/staff-change",
                          json={"slot_id": 1, "party_size": 2, "special_requirements": []},
                          headers=login_as(db, "Employee"))

    assert response.status_code == 404


def test_a_change_without_the_requirements_is_refused(client, db):
    # the page always sends the list: a missing one must not be read as "remove the allergies"
    staff = login_as(db, "Employee")
    anna = add_hiker(db)
    booking = book(client, anna, add_slot(db, [6], hours_ahead=72), 2).json()

    response = client.put(f"/api/reservations/reference/{booking['booking_reference']}/staff-change",
                          json={"slot_id": booking["slot_id"], "party_size": 3}, headers=staff)

    assert response.status_code == 422
