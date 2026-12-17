"""MH-11 - View meal details (through the API): GET /api/slots/availability, GET /api/slots
and GET /api/menus, with the same requests the pages send.

A user sees the meal times of the hut and the menu of each meal: a visitor on the Meal times
& menus page, a hiker on the Book a table page. Reading one menu with its dishes, the slots
listed as the pages read them, the party size and the login are tested in test_menu_shared_by_slots,
test_define_menus, test_slots and test_booking.
"""
import pytest

from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_slot
from test_menu_shared_by_slots import add_dishes, save_menu
from test_slots import login_as

SLOTS = "/api/slots"
MENUS = "/api/menus"


@pytest.fixture(autouse=True)
def no_menu_mail(monkeypatch):
    """Reading a menu mails no one, but a menu saved while a booking uses it would: never wait for the mail server."""
    monkeypatch.setattr("server.service.email_service.send_with_retry", lambda *args, **kwargs: None)


def a_meal_with_a_menu(client, db, *, fixed=False):
    """An employee's upcoming meal with one dish on its menu: returns the slot, the dish and the menu."""
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6], hours_ahead=72)
    dish_id = add_dishes(client, staff, "Polenta with mushrooms")[0]
    menu = save_menu(
        client, staff, name="Autumn menu", isFixed=fixed,
        modifyDishes=[{"id": dish_id, "action": "ADD"}],
        timeSlotId=[{"id": slot, "action": "ADD"}],
    ).json()
    return slot, dish_id, menu


def test_a_visitor_sees_the_menu_of_each_meal_time(client, db):
    slot, _, menu = a_meal_with_a_menu(client, db)
    day = db.get(TimeSlotDAO, slot).date

    # the request of the Meal times & menus page, which needs no account
    response = client.get(f"{SLOTS}/availability", params={"date": day.isoformat()})

    assert response.status_code == 200
    assert [(meal["slot_id"], meal["fixed_menu_id"], meal["alacarte_menu_id"]) for meal in response.json()] == [
        (slot, None, menu["id"])
    ]


def test_the_menu_of_a_meal_is_shown_with_the_meal_time(client, db):
    hiker = login_as(db, "Hiker")
    slot, _, menu = a_meal_with_a_menu(client, db)
    day = db.get(TimeSlotDAO, slot).date

    listed = client.get(f"{SLOTS}?date={day}", headers=hiker).json()[0]

    assert (listed["fixedMenuId"], listed["alacarteMenuId"]) == (None, menu["id"])


def test_the_fixed_menu_of_a_meal_is_shown_as_the_fixed_menu(client, db):
    hiker = login_as(db, "Hiker")
    slot, _, menu = a_meal_with_a_menu(client, db, fixed=True)
    day = db.get(TimeSlotDAO, slot).date

    listed = client.get(f"{SLOTS}?date={day}", headers=hiker).json()[0]

    assert (listed["fixedMenuId"], listed["alacarteMenuId"]) == (menu["id"], None)


def test_a_user_browses_the_menus_without_an_account(client, db):
    _, _, menu = a_meal_with_a_menu(client, db)

    response = client.get(MENUS)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [menu["id"]]
    assert response.json()[0]["name"] == "Autumn menu"
