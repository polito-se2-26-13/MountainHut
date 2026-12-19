"""Integration tests of the search of a hiker in the page Reserve for a hiker (MH-07): GET /api/users/find,
the request the page sends while the employee types the name, the email or the phone of the hiker,
to book a table for them."""
import pytest

from server.models.DAO.user import UserDAO
from test_slots import login_as


def a_hiker(db, first, last, email, phone=None):
    """A hiker of the hut, with the phone the staff hears on the wire when it is given."""
    hiker = UserDAO(email=email, password_hash="x", first_name=first, last_name=last, role="Hiker", phone=phone)
    db.add(hiker)
    db.commit()
    return hiker.id


def find(client, staff, **query):
    return client.get("/api/users/find", params=query, headers=staff)


def test_the_staff_finds_a_hiker_by_the_first_or_the_last_name(client, db):
    anna = a_hiker(db, "Anna", "Rossi", "anna@example.com")
    a_hiker(db, "Marco", "Bianchi", "marco@example.com")
    staff = login_as(db, "Employee")

    assert [h["id"] for h in find(client, staff, name="anna").json()] == [anna]
    # the last name alone, and the whole name with the capitals of the registry
    assert [h["id"] for h in find(client, staff, name="ROSSI").json()] == [anna]
    assert [h["id"] for h in find(client, staff, name="Anna Rossi").json()] == [anna]
    assert [h["email"] for h in find(client, staff, name="anna").json()] == ["anna@example.com"]


def test_the_page_finds_a_hiker_by_a_part_of_the_email(client, db):
    anna = a_hiker(db, "Anna", "Rossi", "anna.rossi@example.com")
    staff = login_as(db, "Employee")

    # the page sends the typed text as the name and as the email, so the hiker is found either way
    found = find(client, staff, name="ANNA.ROSSI@", email="ANNA.ROSSI@").json()

    assert [h["id"] for h in found] == [anna]
    assert (found[0]["firstName"], found[0]["lastName"]) == ("Anna", "Rossi")


def test_the_page_finds_a_hiker_by_the_phone_read_on_the_wire(client, db):
    anna = a_hiker(db, "Anna", "Rossi", "anna@example.com", phone="+393483456789")
    staff = login_as(db, "Employee")

    # the same number with the spaces and the prefix, as the employee writes it down
    found = find(client, staff, name="+39 348 345 6789", email="+39 348 345 6789", phone="+39 348 345 6789").json()

    assert [h["id"] for h in found] == [anna]
    assert found[0]["phone"] == "+393483456789"


def test_the_staff_sees_no_hiker_when_nobody_matches(client, db):
    a_hiker(db, "Anna", "Rossi", "anna@example.com")

    # finding nobody is not a failure: the search went well and the page says so
    assert find(client, login_as(db, "Employee"), name="nobody", email="nobody").json() == []


def test_only_the_hikers_are_found(client, db):
    anna = a_hiker(db, "Anna", "Rossi", "anna@example.com")
    staff = login_as(db, "Employee")
    login_as(db, "Warden")

    assert [h["id"] for h in find(client, staff, name="anna").json()] == [anna]
    # the staff accounts are named "Employee Test" and "Warden Test": they are never offered to book for
    assert find(client, staff, name="test").json() == []


def test_the_search_needs_a_name_an_email_or_a_phone(client, db):
    response = client.get("/api/users/find", headers=login_as(db, "Employee"))

    assert response.status_code == 400
    assert response.json()["message"] == "give a name, an email or a phone"


def test_only_the_staff_searches_the_hikers(client, db):
    assert client.get("/api/users/find", params={"name": "a"}).status_code == 401
    assert client.get("/api/users/find", params={"name": "a"}, headers=login_as(db, "Hiker")).status_code == 403
