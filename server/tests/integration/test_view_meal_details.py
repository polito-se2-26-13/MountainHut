"""MH-11 - View meal details (through the API): GET /api/slots, GET /api/menus,
GET /api/menus/{id} and GET /api/slots/{id}/availability, with the same requests the pages send.

A user sees the meal times of the hut and the menu of each meal, and checks that a meal suits
the party.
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


def test_a_hiker_sees_the_meal_times_of_a_day(client, db):
    hiker = login_as(db, "Hiker")
    slot = add_slot(db, [6], hours_ahead=72)
    meal = db.get(TimeSlotDAO, slot)

    response = client.get(f"{SLOTS}?date={meal.date}", headers=hiker)

    assert response.status_code == 200
    assert response.json() == [{
        "slotId": slot,
        "date": meal.date.isoformat(),
        "startTime": meal.start_time.strftime("%H:%M"),
        "endTime": meal.end_time.strftime("%H:%M"),
        "mealType": "Lunch",
        "fixedMenuId": None,
        "alacarteMenuId": None,
        "tables": [{"tableNumber": f"{slot}-1", "seats": 6}],
    }]


def test_the_menu_of_a_meal_is_shown_with_the_meal_time(client, db):
    hiker = login_as(db, "Hiker")
    slot, dish_id, menu = a_meal_with_a_menu(client, db)
    day = db.get(TimeSlotDAO, slot).date

    listed = client.get(f"{SLOTS}?date={day}", headers=hiker).json()[0]

    assert listed["alacarteMenuId"] == menu["id"]

    # the menu the meal shows can then be opened with its dishes
    detail = client.get(f"{MENUS}/{menu['id']}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Autumn menu"
    assert [dish["id"] for dish in detail.json()["dishes"]] == [dish_id]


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


def test_a_user_checks_that_a_meal_suits_the_party(client, db):
    slot = add_slot(db, [6], hours_ahead=72)

    fits = client.get(f"{SLOTS}/{slot}/availability", params={"party_size": 4})
    too_big = client.get(f"{SLOTS}/{slot}/availability", params={"party_size": 8})

    assert fits.status_code == 200
    assert fits.json()["is_available"] is True
    assert fits.json()["layout_summary"] == f"4 seat(s) at Table {slot}-1"
    assert too_big.json()["is_available"] is False


def test_the_meal_times_need_a_login(client, db):
    add_slot(db, [6], hours_ahead=72)

    assert client.get(SLOTS).status_code == 401
