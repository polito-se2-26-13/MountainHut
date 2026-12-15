"""Integration tests of a menu used by more than one time slot (MH-10, PO issue #59): POST /api/menus.
A change reaches only the time slots it is for, the others keep the menu as it was."""
from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_slot
from test_slots import login_as


def add_dishes(client, staff, *names):
    dishes = [{"name": name, "ingredients": name, "category": "MAIN_COURSE", "price": 12, "currency": "EUR"} for name in names]
    return [dish["id"] for dish in client.post("/api/menus/dishes", json=dishes, headers=staff).json()]


def save_menu(client, staff, **menu):
    return client.post("/api/menus", json={"name": "Alpine lunch", "isFixed": False, **menu}, headers=staff)


def menus_of(db, *slots):
    db.expire_all()
    return [(db.get(TimeSlotDAO, slot).menu_set, db.get(TimeSlotDAO, slot).menu_carte) for slot in slots]


def shared_menu(client, db):
    """A menu with one dish, served on two days."""
    staff = login_as(db, "Employee")
    monday, tuesday = add_slot(db, [4], hours_ahead=72), add_slot(db, [4], hours_ahead=96)
    polenta, = add_dishes(client, staff, "Polenta")
    menu = save_menu(client, staff, modifyDishes=[{"id": polenta, "action": "ADD"}],
                     timeSlotId=[{"id": monday, "action": "ADD"}, {"id": tuesday, "action": "ADD"}]).json()
    return staff, monday, tuesday, polenta, menu["id"]


def test_a_change_for_one_day_leaves_the_other_day_with_the_menu_as_it_was(client, db):
    staff, monday, tuesday, polenta, menu = shared_menu(client, db)
    soup, = add_dishes(client, staff, "Barley soup")

    response = save_menu(client, staff, menuId=menu, name="Alpine lunch with soup",
                         modifyDishes=[{"id": soup, "action": "ADD"}], forTimeSlots=[tuesday])

    assert response.status_code == 201
    changed = response.json()["id"]
    assert changed != menu
    assert menus_of(db, monday, tuesday) == [(None, menu), (None, changed)]
    old = client.get(f"/api/menus/{menu}", headers=staff).json()
    assert old["name"] == "Alpine lunch" and [dish["id"] for dish in old["dishes"]] == [polenta]
    assert sorted(dish["id"] for dish in response.json()["dishes"]) == sorted([polenta, soup])
    # both stay in the list of the saved menus, since both are served on a day to come
    assert {menu, changed} <= {item["id"] for item in client.get("/api/menus", headers=staff).json()}


def test_a_change_for_every_day_keeps_the_same_menu(client, db):
    staff, monday, tuesday, _, menu = shared_menu(client, db)

    response = save_menu(client, staff, menuId=menu, name="Sunday lunch", forTimeSlots=[monday, tuesday])

    assert response.json()["id"] == menu and response.json()["name"] == "Sunday lunch"
    assert menus_of(db, monday, tuesday) == [(None, menu), (None, menu)]


def test_a_change_for_a_day_that_does_not_serve_the_menu_is_refused(client, db):
    staff, monday, tuesday, _, menu = shared_menu(client, db)
    wednesday = add_slot(db, [4], hours_ahead=120)

    response = save_menu(client, staff, menuId=menu, name="Sunday lunch", forTimeSlots=[wednesday])

    assert response.status_code == 409
    assert client.get(f"/api/menus/{menu}", headers=staff).json()["name"] == "Alpine lunch"
    assert menus_of(db, monday, tuesday, wednesday) == [(None, menu), (None, menu), (None, None)]


def test_a_menu_that_becomes_fixed_price_does_not_replace_the_fixed_menu_of_a_day(client, db):
    staff, monday, tuesday, _, menu = shared_menu(client, db)
    fixed = save_menu(client, staff, name="Hut menu", isFixed=True, price=25, timeSlotId=[{"id": monday, "action": "ADD"}]).json()["id"]

    response = save_menu(client, staff, menuId=menu, isFixed=True, price=20, forTimeSlots=[monday])

    assert response.status_code == 409
    assert menus_of(db, monday, tuesday) == [(fixed, menu), (None, menu)]
