"""Integration tests of a change to a dish and to a menu (MH-10): POST /api/menus/dishes and
POST /api/menus with an id, the requests the page Menu management sends.

A dish that is only served in the meals to come is changed where it is; a dish of a meal that
has already been served stays with that meal, and the change goes to a new dish. A change
warns the guests who booked the meal by mail, one mail for each address.
"""
import pytest

from server.models.DAO.menu import DishesDAO
from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_hiker, add_slot, book
from test_dish_library import a_dish, add_allergenes, save_dishes, search
from test_employee_booking import book_for
from test_menu_shared_by_slots import menus_of, save_menu
from test_slots import login_as


@pytest.fixture
def menu_mails(monkeypatch):
    """The warning a change sends to the guests: the tests must not wait for the mail server."""
    sent = []
    monkeypatch.setattr(
        "server.controllers.menu_controller.send_change_menu_email",
        lambda mail: sent.append(mail) or {"status": "SENT"},
    )
    return sent


def change(client, staff, dish):
    return client.post("/api/menus/dishes", json=[dish], headers=staff)


def test_the_staff_changes_a_dish_of_the_library(client, db):
    staff = login_as(db, "Employee")
    polenta, = save_dishes(client, staff, a_dish("Polenta", price=12))

    response = change(client, staff, a_dish("Polenta with mushrooms", id=polenta, price=15))

    assert response.status_code == 201
    changed = response.json()[0]
    assert changed["id"] == polenta
    assert (changed["name"], changed["price"]) == ("Polenta with mushrooms", "15.00")
    # nobody is served it yet, so the dish is changed where it is and the pages keep the same id
    assert db.query(DishesDAO).count() == 1


def test_a_dish_of_a_meal_to_come_is_changed_where_it_is(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6], hours_ahead=72)
    polenta, = save_dishes(client, staff, a_dish("Polenta"))
    menu = save_menu(client, staff, name="Autumn menu", modifyDishes=[{"id": polenta, "action": "ADD"}],
                     timeSlotId=[{"id": slot, "action": "ADD"}]).json()

    changed = change(client, staff, a_dish("Polenta with mushrooms", id=polenta)).json()[0]

    assert changed["id"] == polenta
    served = client.get(f"/api/menus/{menu['id']}").json()
    assert [(dish["id"], dish["name"]) for dish in served["dishes"]] == [(polenta, "Polenta with mushrooms")]


def test_the_meal_of_last_week_keeps_the_dish_it_was_served_with(client, db):
    staff = login_as(db, "Employee")
    polenta, = save_dishes(client, staff, a_dish("Polenta"))
    menu = save_menu(client, staff, name="Last week menu", modifyDishes=[{"id": polenta, "action": "ADD"}]).json()
    past = add_slot(db, [6], hours_ahead=-72)
    db.get(TimeSlotDAO, past).menu_carte = menu["id"]
    db.commit()
    # saved as it is, the dish stays the same and is not copied
    assert change(client, staff, a_dish("Polenta", id=polenta)).json()[0]["id"] == polenta

    response = change(client, staff, a_dish("Polenta with mushrooms", id=polenta))

    assert response.status_code == 201
    changed = response.json()[0]
    # a new dish: the id of the old one stays with the meal that has already been served
    assert changed["id"] != polenta
    assert changed["name"] == "Polenta with mushrooms"
    assert [dish["name"] for dish in client.get(f"/api/menus/{menu['id']}").json()["dishes"]] == ["Polenta"]
    # the old dish leaves the library, the new one is offered
    assert [dish["name"] for dish in search(client, []).json()] == ["Polenta with mushrooms"]


def test_a_change_reaches_the_meals_to_come_and_leaves_the_past_as_it_was(client, db):
    staff = login_as(db, "Employee")
    polenta, = save_dishes(client, staff, a_dish("Polenta"))
    future = add_slot(db, [6], hours_ahead=72)
    menu = save_menu(client, staff, name="Week menu", modifyDishes=[{"id": polenta, "action": "ADD"}],
                     timeSlotId=[{"id": future, "action": "ADD"}]).json()
    past = add_slot(db, [6], hours_ahead=-72)
    db.get(TimeSlotDAO, past).menu_carte = menu["id"]
    db.commit()

    change(client, staff, a_dish("Polenta with mushrooms", id=polenta))

    (_, past_menu), (_, future_menu) = menus_of(db, past, future)
    # the meal of last week keeps the menu and the dish it was served with
    assert past_menu == menu["id"]
    assert [dish["name"] for dish in client.get(f"/api/menus/{past_menu}").json()["dishes"]] == ["Polenta"]
    # the meal to come is served by a copy of the menu, with the new dish
    assert future_menu != menu["id"]
    assert [dish["name"] for dish in client.get(f"/api/menus/{future_menu}").json()["dishes"]] == ["Polenta with mushrooms"]
    # only the copy is still served, the old menu stays in the list of the past
    assert [item["id"] for item in client.get("/api/menus").json()] == [future_menu]


def test_the_allergens_of_a_dish_can_be_changed(client, db):
    staff = login_as(db, "Employee")
    gluten, milk, eggs = add_allergenes(db, "Gluten", "Milk", "Eggs")
    polenta, = save_dishes(client, staff, a_dish("Polenta", allergenes=[gluten]))

    change(client, staff, a_dish("Polenta", id=polenta, allergenes=[milk, eggs]))

    found = search(client, [polenta]).json()[0]
    assert sorted(allergen["name"] for allergen in found["allergenes"]) == ["Eggs", "Milk"]


def test_changing_a_dish_that_is_not_there_is_refused(client, db):
    response = change(client, login_as(db, "Employee"), a_dish("Ghost dish", id=999999))

    assert response.status_code == 404
    assert response.json()["message"] == "dish not found"


@pytest.mark.parametrize("new", [True, False], ids=["new dish", "changed dish"])
def test_a_dish_with_an_allergen_that_is_not_there_is_refused(client, db, new):
    staff = login_as(db, "Employee")
    gluten, = add_allergenes(db, "Gluten")
    polenta, = save_dishes(client, staff, a_dish("Polenta", allergenes=[gluten]))
    dish = a_dish("Polenta", allergenes=[gluten, 999999], **({} if new else {"id": polenta}))

    response = change(client, staff, dish)

    assert response.status_code == 404
    assert db.query(DishesDAO).count() == 1
    assert [allergen["name"] for allergen in search(client, [polenta]).json()[0]["allergenes"]] == ["Gluten"]


@pytest.mark.parametrize("role, status", [("Hiker", 403), (None, 401)])
def test_only_the_staff_changes_a_dish(client, db, role, status):
    headers = login_as(db, role) if role else {}

    assert client.post("/api/menus/dishes", json=[a_dish("Polenta")], headers=headers).status_code == status
    assert db.query(DishesDAO).count() == 0


def a_meal_served_with_a_dish(client, db):
    """A meal to come whose menu has one dish: returns the staff, the slot, the dish and the menu."""
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6], hours_ahead=72)
    polenta, = save_dishes(client, staff, a_dish("Polenta"))
    menu = save_menu(client, staff, name="Autumn menu", modifyDishes=[{"id": polenta, "action": "ADD"}],
                     timeSlotId=[{"id": slot, "action": "ADD"}]).json()
    return staff, slot, polenta, menu


def test_the_guests_who_booked_the_dish_are_warned_by_mail(client, db, menu_mails):
    staff, slot, polenta, _ = a_meal_served_with_a_dish(client, db)
    booking = book(client, add_hiker(db), slot, 2).json()

    change(client, staff, a_dish("Polenta with mushrooms", id=polenta))

    assert [(mail.contactEmail, mail.info[0].bookingRef) for mail in menu_mails] == [
        ("anna@example.com", booking["booking_reference"])
    ]
    # saved again as it is, the dish changes for nobody
    menu_mails.clear()
    assert change(client, staff, a_dish("Polenta with mushrooms", id=polenta)).status_code == 201
    assert menu_mails == []


def test_a_booking_without_an_address_warns_nobody(client, db, menu_mails):
    staff, slot, polenta, _ = a_meal_served_with_a_dish(client, db)
    # the staff books for a guest who left no email: there is nobody to tell
    assert book_for(client, staff, slot).status_code == 201

    change(client, staff, a_dish("Polenta with mushrooms", id=polenta))

    assert menu_mails == []


def test_the_same_address_is_warned_once_with_both_meals(client, db, menu_mails):
    staff = login_as(db, "Employee")
    first, second = add_slot(db, [6], hours_ahead=72), add_slot(db, [6], hours_ahead=96)
    polenta, = save_dishes(client, staff, a_dish("Polenta"))
    save_menu(client, staff, name="Week menu", modifyDishes=[{"id": polenta, "action": "ADD"}],
              timeSlotId=[{"id": first, "action": "ADD"}, {"id": second, "action": "ADD"}])
    # book() leaves anna@example.com as the contact of both bookings, also of the one in Marco's account
    assert book(client, add_hiker(db, "anna@example.com"), first, 2).status_code == 201
    assert book(client, add_hiker(db, "marco@example.com"), second, 2).status_code == 201

    change(client, staff, a_dish("Polenta with mushrooms", id=polenta))

    assert len(menu_mails) == 1
    assert len(menu_mails[0].info) == 2


def test_a_change_of_the_menu_warns_the_guests_who_booked_it(client, db, menu_mails):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6], hours_ahead=72)
    menu = save_menu(client, staff, name="Autumn menu", timeSlotId=[{"id": slot, "action": "ADD"}]).json()
    booking = book(client, add_hiker(db), slot, 2).json()

    save_menu(client, staff, menuId=menu["id"], name="Autumn menu with soup", forTimeSlots=[slot])

    assert [(mail.contactEmail, mail.info[0].bookingRef) for mail in menu_mails] == [
        ("anna@example.com", booking["booking_reference"])
    ]


def test_only_the_guests_of_the_times_that_get_or_lose_the_menu_are_warned(client, db, menu_mails):
    staff = login_as(db, "Employee")
    monday, tuesday, wednesday = (add_slot(db, [6], hours_ahead=hours) for hours in (72, 96, 120))
    menu = save_menu(client, staff, name="Week menu", timeSlotId=[{"id": monday, "action": "ADD"},
                                                                  {"id": tuesday, "action": "ADD"}]).json()["id"]
    on_tuesday, on_wednesday = (book(client, add_hiker(db, email), slot, 2).json()["booking_reference"]
                                for email, slot in (("marco@example.com", tuesday), ("sara@example.com", wednesday)))
    assert book(client, add_hiker(db, "anna@example.com"), monday, 2).status_code == 201

    # the menu leaves Tuesday and reaches Wednesday, Monday keeps it as it was
    save_menu(client, staff, menuId=menu, name="Week menu", timeSlotId=[{"id": tuesday, "action": "CANCEL"},
                                                                        {"id": wednesday, "action": "ADD"}])

    assert sorted(info.bookingRef for mail in menu_mails for info in mail.info) == sorted([on_tuesday, on_wednesday])
    # saved again as it is, the menu changes for nobody
    menu_mails.clear()
    assert save_menu(client, staff, menuId=menu, name="Week menu").status_code == 201
    assert menu_mails == []
