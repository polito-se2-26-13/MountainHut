"""Integration tests of the Define slot capacity story (MH-02): GET and POST /api/slots,
with the same requests the pages send."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.DAO.user import UserDAO
from server.service.auth_service import generate_token

DAY = (date.today() + timedelta(days=7)).isoformat()
OTHER_DAY = (date.today() + timedelta(days=8)).isoformat()


def login_as(db, role):
    user = UserDAO(email=f"{role.lower()}@example.com", password_hash="x", first_name=role, last_name="Test", role=role)
    db.add(user)
    db.commit()
    return {"Authorization": f"Bearer {generate_token(user)}"}


def slot(tables, day=DAY, start="12:00", end="13:00", **extra):
    return {
        "date": day,
        "startTime": start,
        "endTime": end,
        "tables": [{"tableNumber": number, "seats": seats} for number, seats in tables],
        **extra,
    }


def test_employee_creates_a_new_slot_with_new_tables(client, db):
    employee = login_as(db, "Employee")

    response = client.post("/api/slots", json=slot([("T1", 4), ("T2", 2)], mealType="Lunch"), headers=employee)

    assert response.status_code == 201
    saved = response.json()
    assert saved["slotId"] == db.query(TimeSlotDAO).one().id
    assert saved["date"] == DAY
    assert saved["startTime"] == "12:00"
    assert saved["endTime"] == "13:00"
    assert saved["mealType"] == "Lunch"
    assert saved["tables"] == [{"tableNumber": "T1", "seats": 4}, {"tableNumber": "T2", "seats": 2}]
    assert saved["message"]
    assert db.query(TableDAO).count() == 2


def test_slots_of_a_date_are_listed_as_the_pages_read_them(client, db):
    employee = login_as(db, "Employee")
    created = client.post("/api/slots", json=slot([("T1", 4), ("T2", 2)]), headers=employee).json()
    client.post("/api/slots", json=slot([("T1", 4)], day=OTHER_DAY), headers=employee)

    response = client.get(f"/api/slots?date={DAY}", headers=employee)
    assert response.status_code == 200
    assert response.history == []
    assert response.json() == [{
        "slotId": created["slotId"],
        "date": DAY,
        "startTime": "12:00",
        "endTime": "13:00",
        "mealType": None,
        "fixedMenuId": None,
        "alacarteMenuId": None,
        "tables": [{"tableNumber": "T1", "seats": 4}, {"tableNumber": "T2", "seats": 2}],
    }]


def test_a_new_table_keeps_its_area_and_an_old_one_keeps_its_own(client, db):
    # the staff page shows the tables grouped by area: the area typed for a new table must not be lost on the way
    employee = login_as(db, "Employee")
    db.add(TableDAO(table_number="T1", capacity=4, location="Main hall"))
    db.commit()
    body = slot([("T1", 4), ("T20", 2)])
    body["tables"][0]["location"] = "Terrace"
    body["tables"][1]["location"] = "  Terrace "

    assert client.post("/api/slots", json=body, headers=employee).status_code == 201

    areas = {table.table_number: table.location for table in db.query(TableDAO).all()}
    assert areas == {"T1": "Main hall", "T20": "Terrace"}


def test_a_table_name_in_other_case_is_the_same_table(client, db):
    # PO #47: a table always has its seats, also when its name is typed as "t1" instead of "T1"
    employee = login_as(db, "Employee")
    db.add(TableDAO(table_number="T1", capacity=4))
    db.commit()

    assert client.post("/api/slots", json=slot([("t1", 6)]), headers=employee).status_code == 409
    assert client.post("/api/slots", json=slot([("T2", 2), ("t2", 2)], start="14:00", end="15:00"), headers=employee).status_code == 422
    response = client.post("/api/slots", json=slot([("t1", 4)], start="16:00", end="17:00"), headers=employee)

    assert response.status_code == 201
    assert [table.table_number for table in db.query(TableDAO).all()] == ["T1"]


def test_the_copy_of_a_week_reads_a_table_name_in_other_case_as_the_same_table(client, db):
    employee = login_as(db, "Employee")
    db.add(TableDAO(table_number="T1", capacity=4))
    db.commit()

    assert client.post("/api/slots/copy-week", json=[slot([("t1", 6)])], headers=employee).status_code == 409
    assert client.post("/api/slots/copy-week", json=[slot([("t1", 4)])], headers=employee).status_code == 201
    assert [table.table_number for table in db.query(TableDAO).all()] == ["T1"]


def test_the_list_of_times_says_how_many_tables_each_slot_has(client, db):
    # the slot page offers the tables of a saved slot for reuse, but a slot can exist with none (PO #17)
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 4), ("T2", 2)]), headers=employee)
    client.post("/api/slots", json=slot([], start="19:00", end="20:00"), headers=employee)

    times = client.get("/api/slots/times", headers=employee).json()

    assert sorted((t["startTime"], t["tableCount"]) for t in times) == [("12:00", 2), ("19:00", 0)]


def test_only_employee_and_warden_can_create_slots(client, db):
    hiker = login_as(db, "Hiker")
    warden = login_as(db, "Warden")

    assert client.post("/api/slots", json=slot([("T1", 4)])).status_code == 401
    assert client.post("/api/slots", json=slot([("T1", 4)]), headers=hiker).status_code == 403
    assert client.post("/api/slots", json=slot([("T1", 4)]), headers=warden).status_code == 201


def test_hiker_and_warden_can_list_the_slots(client, db):
    hiker = login_as(db, "Hiker")
    warden = login_as(db, "Warden")

    assert client.get(f"/api/slots?date={DAY}").status_code == 401
    assert client.get(f"/api/slots?date={DAY}", headers=hiker).status_code == 200
    assert client.get(f"/api/slots?date={DAY}", headers=warden).status_code == 200


def test_same_table_on_another_date_keeps_its_seats(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 6)]), headers=employee)

    # PO issue 47: a table always has the same seats, a slot only chooses which tables it uses
    assert client.post("/api/slots", json=slot([("T1", 6)], day=OTHER_DAY), headers=employee).status_code == 201
    refused = client.post("/api/slots", json=slot([("T1", 8)], day=OTHER_DAY, start="19:00", end="20:00"), headers=employee)

    assert refused.status_code == 409
    assert refused.json()["message"] == "table T1 has 6 seats"
    assert db.query(TableDAO).count() == 1
    # the refused slot of 19:00 was not saved
    assert [s["startTime"] for s in client.get(f"/api/slots?date={OTHER_DAY}", headers=employee).json()] == ["12:00"]


def test_saving_the_same_times_again_does_not_create_a_second_slot(client, db):
    employee = login_as(db, "Employee")
    first = client.post("/api/slots", json=slot([("T1", 4)], mealType="Lunch"), headers=employee).json()

    second = client.post("/api/slots", json=slot([("T2", 2)],mealType="Lunch"), headers=employee).json()

    assert second["slotId"] == first["slotId"]
    assert db.query(TimeSlotDAO).count() == 1


def test_saving_a_slot_again_cannot_change_the_seats_of_a_table(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 6)]), headers=employee)

    assert client.post("/api/slots", json=slot([("T1", 4)]), headers=employee).status_code == 409

    assert client.get(f"/api/slots?date={DAY}", headers=employee).json()[0]["tables"] == [{"tableNumber": "T1", "seats": 6}]


def test_refused_request_leaves_nothing_behind(client, db):
    employee = login_as(db, "Employee")

    assert client.post("/api/slots", json=slot([("T1", 4), ("T2", 0)]), headers=employee).status_code == 422
    assert client.post("/api/slots", json=slot([("T1", 4)], start="14:00"), headers=employee).status_code == 422

    assert db.query(TimeSlotDAO).count() == 0
    assert db.query(TableDAO).count() == 0


def test_a_slot_cannot_overlap_another_of_the_same_day(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 4)]), headers=employee)

    assert client.post("/api/slots", json=slot([("T2", 4)], start="12:30", end="13:30"), headers=employee).status_code == 409
    assert client.post("/api/slots", json=slot([("T2", 4)], start="11:00", end="14:00"), headers=employee).status_code == 409
    # one after the other is fine, and so is the same time on another day
    assert client.post("/api/slots", json=slot([("T2", 4)], start="13:00", end="14:00"), headers=employee).status_code == 201
    assert client.post("/api/slots", json=slot([("T2", 4)], day=OTHER_DAY, start="12:30", end="13:30"), headers=employee).status_code == 201


def test_saving_the_same_times_with_another_meal_keeps_one_slot(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 4)], mealType="Lunch"), headers=employee)

    # PO issue 31: the same times again are the same slot, whatever the meal, or a hiker could book both
    assert client.post("/api/slots", json=slot([("T1", 4)], mealType="Dinner"), headers=employee).status_code == 201
    assert client.post("/api/slots", json=slot([("T1", 4)]), headers=employee).status_code == 201

    assert db.query(TimeSlotDAO).count() == 1
    # the meal chosen the second time is kept, and a save without a meal leaves it as it is
    assert db.query(TimeSlotDAO).one().meal_type == "Dinner"


def test_overlap_is_found_also_with_the_times_of_the_sample_data(client, db):
    employee = login_as(db, "Employee")
    # the sample data writes 12:00:00, while the server writes 12:00:00.000000
    db.execute(text("INSERT INTO time_slots (date, start_time, end_time, status) VALUES (:day, '12:00:00', '13:00:00', 'OPEN')"), {"day": DAY})
    db.commit()

    assert client.post("/api/slots", json=slot([("T2", 4)], start="12:30", end="13:30"), headers=employee).status_code == 409


def test_a_slot_in_the_past_is_refused(client, db):
    employee = login_as(db, "Employee")
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    assert client.post("/api/slots", json=slot([("T1", 4)], day=yesterday), headers=employee).status_code == 422
    # started half an hour ago in Italy: a server clock in UTC would still see it in the future
    started = datetime.now(ZoneInfo("Europe/Rome")) - timedelta(minutes=30)
    late = slot([("T1", 4)], day=started.date().isoformat(), start=started.strftime("%H:%M"), end="23:59")
    assert client.post("/api/slots", json=late, headers=employee).status_code == 422
    assert db.query(TimeSlotDAO).count() == 0


def test_a_time_with_a_utc_offset_is_refused(client, db):
    employee = login_as(db, "Employee")

    assert client.post("/api/slots", json=slot([("T1", 4)], start="12:00+01:00"), headers=employee).status_code == 422
    assert client.post("/api/slots", json=slot([("T1", 4)], start="12:00+01:00", end="13:00+01:00"), headers=employee).status_code == 422
    assert db.query(TimeSlotDAO).count() == 0


def test_slots_are_listed_by_date_and_time(client, db):
    employee = login_as(db, "Employee")
    client.post("/api/slots", json=slot([("T1", 4)], day=OTHER_DAY, start="08:00", end="09:00"), headers=employee)
    client.post("/api/slots", json=slot([("T1", 4)], start="19:00", end="20:00"), headers=employee)
    client.post("/api/slots", json=slot([("T1", 4)], start="12:00", end="13:00"), headers=employee)

    listed = client.get("/api/slots", headers=employee).json()

    assert [(s["date"], s["startTime"]) for s in listed] == [(DAY, "12:00"), (DAY, "19:00"), (OTHER_DAY, "08:00")]


def test_tables_need_a_name_written_once(client, db):
    employee = login_as(db, "Employee")

    for tables in ([("", 4)], [("   ", 4)], [("x" * 51, 4)], [("T1", 4), ("T1", 2)]):
        assert client.post("/api/slots", json=slot(tables), headers=employee).status_code == 422
    assert db.query(TimeSlotDAO).count() == 0
    assert db.query(TableDAO).count() == 0


def test_slot_without_tables_has_no_seats(client, db):
    employee = login_as(db, "Employee")

    created = client.post("/api/slots", json=slot([]), headers=employee).json()

    assert client.get(f"/api/slots/{created['slotId']}/availability").json()["total_capacity"] == 0
    # it is still in the list, so the Employee can find it and add the tables
    listed = client.get(f"/api/slots?date={DAY}", headers=employee).json()
    assert [(s["slotId"], s["tables"]) for s in listed] == [(created["slotId"], [])]


def test_hiker_books_a_slot_created_by_the_employee(client, db):
    employee = login_as(db, "Employee")
    hiker = login_as(db, "Hiker")
    client.post("/api/slots", json=slot([("T1", 8)]), headers=employee)
    listed = client.get(f"/api/slots?date={DAY}", headers=hiker).json()[0]

    booking = client.post("/api/reservations", json={
        "slot_id": listed["slotId"],
        "party_size": 8,
        "contact_name": "Anna Rossi",
        "contact_email": "anna@example.com",
    }, headers=hiker)

    assert booking.status_code == 201
    assert booking.history == []
    assert booking.json()["assigned_tables"][0]["table_number"] == "T1"
    assert client.get(f"/api/slots/{listed['slotId']}/availability").json()["remaining_seats"] == 0


def test_saving_a_slot_again_keeps_its_bookings(client, db):
    employee = login_as(db, "Employee")
    hiker = login_as(db, "Hiker")
    created = client.post("/api/slots", json=slot([("T1", 6)]), headers=employee).json()
    # user_id for the code on dev, the login for the code that takes the hiker from the token
    client.post("/api/reservations", json={
        "slot_id": created["slotId"], "party_size": 5, "user_id": db.query(UserDAO).filter_by(role="Hiker").one().id,
        "contact_name": "Anna Rossi", "contact_email": "anna@example.com",
    }, headers=hiker)

    assert client.post("/api/slots", json=slot([("T1", 6)], mealType="Lunch"), headers=employee).status_code == 201

    availability = client.get(f"/api/slots/{created['slotId']}/availability").json()
    assert (availability["total_capacity"], availability["reserved_seats"]) == (6, 5)
