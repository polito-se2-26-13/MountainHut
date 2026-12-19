"""Integration tests of the dishes the pages load (MH-10, MH-11): GET /api/menus/allergenes and
POST /api/menus/dishes/search, with the same requests the pages send.

The page Menu management loads the whole library of the dishes and the allergens to choose from;
the pages Meal times & menus and Book a table load the dishes of one menu, with no account,
to show them to the guests. The photo of a dish is uploaded and read in test_dish_images.
"""
from server.models.DAO.menu import AllergenesDAO, DishesDAO
from test_slots import login_as


def add_allergenes(db, *names):
    """The allergens of the library, as the load of the page finds them."""
    rows = [AllergenesDAO(name=name) for name in names]
    db.add_all(rows)
    db.commit()
    return [row.id for row in rows]


def a_dish(name="Polenta", **extra):
    return {"name": name, "ingredients": name, "category": "MAIN_COURSE", "price": 12, "currency": "EUR", **extra}


def save_dishes(client, staff, *dishes):
    return [dish["id"] for dish in client.post("/api/menus/dishes", json=list(dishes), headers=staff).json()]


def search(client, ids, headers=None):
    """The request of the menu pages: the ids of the dishes they want, or [] for the whole library."""
    return client.post("/api/menus/dishes/search", json=ids, headers=headers or {})


def names(response):
    return [dish["name"] for dish in response.json()]


def test_the_page_loads_the_whole_dish_library(client, db):
    staff = login_as(db, "Employee")
    save_dishes(client, staff, a_dish("Polenta"), a_dish("Barley soup"))

    # no account: the library is read on the pages of the guests as well
    response = search(client, [])

    assert response.status_code == 200
    dishes = response.json()
    assert sorted(names(response)) == ["Barley soup", "Polenta"]
    assert all(dish["image"] is None for dish in dishes)
    assert all(dish["allergenes"] == [] for dish in dishes)


def test_the_pages_load_only_the_dishes_of_the_menu_they_show(client, db):
    staff = login_as(db, "Employee")
    polenta, _soup = save_dishes(client, staff, a_dish("Polenta"), a_dish("Barley soup"))

    # the Meal times & menus page asks for the dishes of the menu of the meal it is showing
    assert names(search(client, [polenta])) == ["Polenta"]


def test_an_id_of_a_dish_that_is_not_there_simply_returns_nothing(client, db):
    # a page may still hold the id of a dish that has just been removed: it stays empty, it does not fail
    response = search(client, [999999])

    assert response.status_code == 200
    assert response.json() == []


def test_a_dish_is_shown_with_its_allergens(client, db):
    staff = login_as(db, "Employee")
    gluten, milk = add_allergenes(db, "Gluten", "Milk")
    polenta, = save_dishes(client, staff, a_dish("Polenta", allergenes=[gluten, milk]))

    found = search(client, [polenta]).json()[0]

    assert sorted(allergen["name"] for allergen in found["allergenes"]) == ["Gluten", "Milk"]


def test_the_page_loads_the_allergens_to_choose_from(client, db):
    add_allergenes(db, "Gluten", "Milk", "Eggs")

    response = client.get("/api/menus/allergenes")

    assert response.status_code == 200
    assert sorted(item["name"] for item in response.json()) == ["Eggs", "Gluten", "Milk"]


def test_the_library_shows_only_the_dishes_in_use(client, db):
    staff = login_as(db, "Employee")
    _, retired = save_dishes(client, staff, a_dish("Polenta"), a_dish("Old dish"))
    # the dish an edit replaced leaves the library, the same way the repository retires it
    db.get(DishesDAO, retired).show = False
    db.commit()

    assert names(search(client, [])) == ["Polenta"]
    # the id is still read where it is used, so a menu of the past keeps showing it
    assert names(search(client, [retired])) == ["Old dish"]
