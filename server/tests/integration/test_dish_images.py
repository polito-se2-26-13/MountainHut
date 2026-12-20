"""Integration tests of the photos of the dishes: POST /api/images, the upload of the page Menu management,
and GET /api/images/{id}, the read of the guests' menu pages. The images are real, because the server reads
them, checks them and keeps them as they arrive, and they land in uploads/images like in the running server."""
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from server.config.config import UPLOAD_DIR
from server.models.DAO.image import ImagesDAO
from server.models.DAO.menu import DishesDAO
from test_booking import add_slot
from test_menu_shared_by_slots import save_menu
from test_slots import login_as


def a_photo(fmt="JPEG", size=(4, 4)):
    """A real image of the given format, as the page uploads it."""
    buffer = BytesIO()
    Image.new("RGB", size).save(buffer, format=fmt)
    return buffer.getvalue()


def upload(client, headers, content, filename="dish.jpg", media="image/jpeg"):
    return client.post("/api/images", files={"image": (filename, content, media)}, headers=headers)


@pytest.fixture
def uploads():
    """The folder the images land in: what the test adds is removed again, so the folder stays as it was."""
    before = set(UPLOAD_DIR.iterdir())
    yield UPLOAD_DIR
    for path in UPLOAD_DIR.iterdir():
        if path not in before:
            path.unlink()


@pytest.mark.parametrize("role", ["Employee", "Warden"])
def test_the_hut_staff_uploads_the_photo_of_a_dish(client, db, uploads, role):
    photo = a_photo()

    response = upload(client, login_as(db, role), photo)

    assert response.status_code == 201
    stored = response.json()
    assert stored["contentType"] == "image/jpeg"
    assert stored["fileSize"] == len(photo)
    # the same file the server wrote on disk, and the row that lets the pages serve it again
    row = db.get(ImagesDAO, stored["id"])
    assert (row.content_type, row.file_size) == ("image/jpeg", len(photo))
    assert (Path.cwd() / "uploads" / row.image_path).read_bytes() == photo


# JPEG is the upload above
@pytest.mark.parametrize("fmt, content_type", [("PNG", "image/png"), ("WEBP", "image/webp")])
def test_the_photo_keeps_the_format_it_arrived_in(client, db, uploads, fmt, content_type):
    photo = a_photo(fmt=fmt)

    response = upload(client, login_as(db, "Employee"), photo, filename=f"dish.{fmt.lower()}")

    assert response.status_code == 201
    assert response.json()["contentType"] == content_type
    assert db.get(ImagesDAO, response.json()["id"]).content_type == content_type


def test_the_photo_is_served_back_to_the_guests(client, db, uploads):
    # the menu pages put the photo in an <img>, with no token: the read is open
    photo = a_photo(fmt="PNG")
    created = upload(client, login_as(db, "Employee"), photo, filename="dish.png", media="image/png").json()

    response = client.get(f"/api/images/{created['id']}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == photo


def test_a_file_that_is_not_an_image_is_refused(client, db, uploads):
    response = upload(client, login_as(db, "Employee"), b"this is a note, not a photo",
                      filename="note.txt", media="text/plain")

    assert response.status_code == 415
    assert response.json()["message"] == "Invalid image file"
    assert db.query(ImagesDAO).count() == 0


def test_an_empty_photo_is_refused(client, db, uploads):
    response = upload(client, login_as(db, "Employee"), b"")

    assert response.status_code == 415
    assert response.json()["message"] == "Empty image"
    assert db.query(ImagesDAO).count() == 0


def test_a_photo_without_the_file_is_refused(client, db):
    response = client.post("/api/images", headers=login_as(db, "Employee"))

    assert response.status_code == 422
    assert db.query(ImagesDAO).count() == 0


def test_the_upload_is_only_for_the_hut_staff(client, db, uploads):
    photo = a_photo()

    assert upload(client, None, photo).status_code == 401
    assert upload(client, login_as(db, "Hiker"), photo).status_code == 403
    assert db.query(ImagesDAO).count() == 0


def test_an_unknown_photo_is_not_found(client, db):
    response = client.get("/api/images/999")

    assert response.status_code == 404
    assert response.json()["message"] == "Image not found"


def test_a_photo_whose_file_is_gone_is_not_found(client, db, uploads):
    created = upload(client, login_as(db, "Employee"), a_photo()).json()
    (Path.cwd() / "uploads" / db.get(ImagesDAO, created["id"]).image_path).unlink()

    response = client.get(f"/api/images/{created['id']}")

    assert response.status_code == 404
    assert response.json()["message"] == "Image file not found"



# MH-10 / MH-11: the photo travels with the dish and with the menu of a meal
def a_dish(image_id=None):
    return {"name": "Polenta", "ingredients": "Polenta", "category": "MAIN_COURSE",
            "price": 12, "currency": "EUR", "imageId": image_id}


def shown(photo):
    """The photo as the pages read it inside a dish."""
    return {"id": photo["id"], "contentType": photo["contentType"], "fileSize": photo["fileSize"]}


def a_saved_dish_with_a_photo(client, staff):
    photo = upload(client, staff, a_photo(fmt="PNG"), filename="polenta.png", media="image/png").json()
    dish = client.post("/api/menus/dishes", json=[a_dish(photo["id"])], headers=staff).json()[0]
    return photo, dish


def lose_the_photo(db, dish_id):
    """The photo row of a dish is gone, the dish still points at it."""
    db.query(DishesDAO).filter_by(id=dish_id).update({"image_id": 999999})
    db.commit()


def test_the_library_lists_a_dish_with_its_photo(client, db, uploads):
    photo, dish = a_saved_dish_with_a_photo(client, login_as(db, "Employee"))

    found = client.post("/api/menus/dishes/search", json=[dish["id"]]).json()[0]

    assert found["image"] == shown(photo)


def test_the_menu_of_a_meal_is_shown_with_the_photo_of_its_dishes(client, db, uploads):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6], hours_ahead=72)
    photo, dish = a_saved_dish_with_a_photo(client, staff)
    menu = save_menu(client, staff, name="Autumn menu", modifyDishes=[{"id": dish["id"], "action": "ADD"}],
                     timeSlotId=[{"id": slot, "action": "ADD"}]).json()

    # anyone reads the menu of a meal, also the guests without an account
    served = client.get(f"/api/menus/{menu['id']}")

    assert served.status_code == 200
    assert served.json()["dishes"][0]["image"] == shown(photo)


def test_a_dish_saved_with_a_photo_that_is_not_there_is_refused(client, db):
    response = client.post("/api/menus/dishes", json=[a_dish(999999)], headers=login_as(db, "Employee"))

    # the database refuses the link to a photo that is not there, before the dish is saved
    assert response.status_code == 404
    assert response.json()["message"] == "image not uploaded yet"
    assert db.query(DishesDAO).count() == 0


def test_a_menu_saved_with_a_dish_photo_that_is_not_there_is_refused(client, db):
    staff = login_as(db, "Employee")
    dish = client.post("/api/menus/dishes", json=[a_dish()], headers=staff).json()[0]
    lose_the_photo(db, dish["id"])

    response = save_menu(client, staff, name="Autumn menu", modifyDishes=[{"id": dish["id"], "action": "ADD"}])

    assert response.status_code == 404
    assert response.json()["message"] == "image not found"


def test_a_menu_whose_dish_has_lost_its_photo_is_refused(client, db):
    staff = login_as(db, "Employee")
    dish = client.post("/api/menus/dishes", json=[a_dish()], headers=staff).json()[0]
    menu = save_menu(client, staff, name="Autumn menu", modifyDishes=[{"id": dish["id"], "action": "ADD"}]).json()
    lose_the_photo(db, dish["id"])

    response = client.get(f"/api/menus/{menu['id']}")

    assert response.status_code == 404
    assert response.json()["message"] == "image not found"


def test_a_dish_of_a_menu_whose_photo_is_gone_is_reported(client, db):
    staff = login_as(db, "Employee")
    dish = client.post("/api/menus/dishes", json=[a_dish()], headers=staff).json()[0]
    lose_the_photo(db, dish["id"])

    response = client.post("/api/menus/dishes/search", json=[dish["id"]])

    assert response.status_code == 404
    assert response.json()["message"] == "image not found"
