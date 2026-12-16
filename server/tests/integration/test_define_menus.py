"""MH-10 - Define menus (through the API): POST/GET /api/menus and POST /api/menus/dishes.

The employee writes the menu of the defined slots as free text, can reuse and change a
previous menu, changes a menu only before the slot it is used in, and a menu can be removed
from the future slots only: the past ones keep it.
A menu used by more than one slot (PO issue #59) is tested in test_menu_shared_by_slots.
"""
import pytest

from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_slot
from test_slots import login_as

MENUS = "/api/menus"


@pytest.fixture(autouse=True)
def no_menu_mail(monkeypatch):
    """A menu change warns the customers by mail: the tests must not wait for the mail server."""
    monkeypatch.setattr("server.service.email_service.send_with_retry", lambda *args, **kwargs: None)


def add_dishes(client, staff, *names):
    payload = [
        {"name": name, "ingredients": name, "category": "MAIN_COURSE", "price": 12, "currency": "EUR"}
        for name in names
    ]
    response = client.post(f"{MENUS}/dishes", json=payload, headers=staff)
    assert response.status_code == 201
    return [dish["id"] for dish in response.json()]


def save_menu(client, staff, **menu):
    return client.post(MENUS, json={"name": "Alpine menu", "isFixed": False, **menu}, headers=staff)


def menu_of(db, slot_id):
    """The menus the slot is served with, read from the database."""
    db.expire_all()
    slot = db.get(TimeSlotDAO, slot_id)
    return (slot.menu_set, slot.menu_carte)


def test_an_employee_writes_a_free_text_menu_that_keeps_its_formatting(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [4], hours_ahead=72)
    notes = "**Cheese board**\n* Starters\n  - Polenta\n  - Mushrooms\n_Served with bread_"

    response = save_menu(client, staff, name="Autumn menu", notes=notes,
                         timeSlotId=[{"id": slot, "action": "ADD"}])

    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Autumn menu"
    assert created["notes"] == notes
    assert menu_of(db, slot) == (None, created["id"])
    # anyone can read the menu of a slot, also without an account
    read = client.get(f"{MENUS}/{created['id']}")
    assert read.status_code == 200
    assert read.json()["notes"] == notes
    assert created["id"] in [item["id"] for item in client.get(MENUS).json()]


def test_an_employee_sees_the_menu_with_its_dishes(client, db):
    staff = login_as(db, "Employee")
    [polenta] = add_dishes(client, staff, "Polenta")
    menu = save_menu(client, staff, name="Polenta menu",
                     modifyDishes=[{"id": polenta, "action": "ADD"}]).json()

    response = client.get(f"{MENUS}/{menu['id']}")

    assert response.status_code == 200
    assert [dish["id"] for dish in response.json()["dishes"]] == [polenta]


def test_the_menu_of_an_unknown_id_is_not_found(client):
    assert client.get(f"{MENUS}/999999").status_code == 404


def test_a_previous_menu_can_be_reused_on_another_slot(client, db):
    staff = login_as(db, "Employee")
    first = add_slot(db, [4], hours_ahead=72)
    second = add_slot(db, [4], hours_ahead=96)
    menu = save_menu(client, staff, name="Reusable menu",
                     timeSlotId=[{"id": first, "action": "ADD"}]).json()

    response = save_menu(client, staff, menuId=menu["id"], name=menu["name"],
                         timeSlotId=[{"id": second, "action": "ADD"}])

    assert response.status_code == 201
    assert response.json()["id"] == menu["id"]
    assert menu_of(db, first) == (None, menu["id"])
    assert menu_of(db, second) == (None, menu["id"])


def test_a_menu_cannot_be_written_for_a_slot_that_has_started(client, db):
    staff = login_as(db, "Employee")
    past = add_slot(db, [4], hours_ahead=-3)

    response = save_menu(client, staff, name="Too late",
                         timeSlotId=[{"id": past, "action": "ADD"}])

    assert response.status_code == 409
    assert menu_of(db, past) == (None, None)


def test_a_menu_can_be_removed_from_a_future_slot(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [4], hours_ahead=72)
    menu = save_menu(client, staff, name="To be removed",
                     timeSlotId=[{"id": slot, "action": "ADD"}]).json()
    assert menu_of(db, slot) == (None, menu["id"])

    response = save_menu(client, staff, menuId=menu["id"], name="To be removed",
                         timeSlotId=[{"id": slot, "action": "CANCEL"}])

    assert response.status_code == 201
    assert menu_of(db, slot) == (None, None)


def test_a_menu_of_a_slot_that_has_started_is_not_removed(client, db):
    staff = login_as(db, "Employee")
    menu = save_menu(client, staff, name="Fixed week").json()
    past = add_slot(db, [4], hours_ahead=-3)
    db.get(TimeSlotDAO, past).menu_carte = menu["id"]
    db.commit()

    response = save_menu(client, staff, menuId=menu["id"], name="Fixed week",
                         timeSlotId=[{"id": past, "action": "CANCEL"}])

    assert response.status_code == 409
    assert menu_of(db, past) == (None, menu["id"])


def test_only_the_staff_can_define_a_menu(client, db):
    hiker = login_as(db, "Hiker")
    warden = login_as(db, "Warden")

    assert save_menu(client, None, name="No account").status_code == 401
    assert save_menu(client, hiker, name="Hiker menu").status_code == 403
    assert save_menu(client, warden, name="Warden menu").status_code == 201
