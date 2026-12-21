"""Integration tests of the search of Manage reservations (MH-13): POST /api/reservations/search."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from server.models.DAO.time_slot import TimeSlotDAO
from test_booking import add_hiker, add_slot, book
from test_employee_booking import book_for
from test_slots import login_as


def test_the_staff_find_a_booking_by_a_part_of_the_name(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6, 6])
    for name in ["Marco Bianchi", "Anna Rossi"]:
        assert book_for(client, staff, slot, contact_name=name, contact_phone="+393401112233").status_code == 201

    def names(text):
        response = client.post("/api/reservations/search", json={"contactName": text}, headers=staff)
        assert response.status_code == 200
        return [booking["contactName"] for booking in response.json()]

    assert names("bianchi") == ["Marco Bianchi"]
    assert names("ANNA ROSSI") == ["Anna Rossi"]
    # what is typed is looked for as it is, not as a pattern
    assert names("%") == []
    assert names("_") == []


def references(client, staff, **filters):
    """The booking references the search finds, with the filters as the page Manage reservations sends them."""
    response = client.post("/api/reservations/search", json=filters, headers=staff)
    assert response.status_code == 200
    return {booking["bookingReference"] for booking in response.json()}


def test_without_a_date_the_staff_finds_the_bookings_from_today_on(client, db):
    staff = login_as(db, "Employee")
    coming, past = add_slot(db, [6], hours_ahead=24), add_slot(db, [6], hours_ahead=48)
    coming_ref = book_for(client, staff, coming).json()["booking_reference"]
    past_ref = book_for(client, staff, past).json()["booking_reference"]
    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    db.query(TimeSlotDAO).filter_by(id=past).update({"date": today - timedelta(days=1)})
    db.commit()

    found = references(client, staff, dateMin=f"{today}T00:00:00")

    assert coming_ref in found
    assert past_ref not in found


def test_the_staff_finds_the_bookings_of_a_chosen_day(client, db):
    staff = login_as(db, "Employee")
    # the day before and the day after are left out
    before, chosen, after = (add_slot(db, [6], hours_ahead=hours) for hours in (24, 72, 120))
    for slot in (before, after):
        book_for(client, staff, slot)
    chosen_ref = book_for(client, staff, chosen).json()["booking_reference"]
    day = db.get(TimeSlotDAO, chosen).date

    assert references(client, staff, dateMin=f"{day}T00:00:00", dateMax=f"{day}T23:59:59") == {chosen_ref}


def test_the_staff_finds_the_bookings_of_a_number_of_guests(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6, 6, 6])
    for guests in (2, 6):
        book_for(client, staff, slot, party_size=guests)
    five = book_for(client, staff, slot, party_size=5).json()["booking_reference"]

    assert references(client, staff, partySizeMin=5, partySizeMax=5) == {five}


def test_the_search_also_filters_by_meal_email_and_phone(client, db):
    # no page sends these filters yet, the API offers them
    staff = login_as(db, "Employee")
    lunch, dinner = add_slot(db, [6]), add_slot(db, [6], hours_ahead=48)
    db.query(TimeSlotDAO).filter_by(id=dinner).update({"meal_type": "Dinner"})
    db.commit()
    lunch_ref = book(client, add_hiker(db), lunch, 2).json()["booking_reference"]
    dinner_ref = book_for(client, staff, dinner, contact_phone="+393409998877").json()["booking_reference"]

    assert references(client, staff, mealType="Dinner") == {dinner_ref}
    assert references(client, staff, contactMail="ANNA@example.com") == {lunch_ref}
    assert references(client, staff, contactNumber="+393409998877") == {dinner_ref}
