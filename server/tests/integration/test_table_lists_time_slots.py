"""Integration tests for listing tables and time slots (MH-100)."""

from datetime import date, time

from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import TimeSlotDAO
from server.models.DAO.user import UserDAO
from server.service.auth_service import generate_token


def create_user(db, role, email):
    user = UserDAO(
        email=email,
        password_hash="x",
        first_name="Test",
        last_name="User",
        role=role,
    )
    db.add(user)
    db.commit()
    return user


def auth_headers(user):
    return {"Authorization": f"Bearer {generate_token(user)}"}


def test_employee_can_get_tables(client, db):
    employee = create_user(db, "Employee", "employee@example.com")

    table1 = TableDAO(table_number="T-01", capacity=4, location="Indoor")
    table2 = TableDAO(table_number="T-02", capacity=2, location="Terrace")
    db.add_all([table1, table2])
    db.commit()

    response = client.get("/api/slots/tables", headers=auth_headers(employee))

    assert response.status_code == 200
    data = response.json()

    assert isinstance(data, list)
    table_numbers = {table["tableNumber"] for table in data}
    assert {"T-01", "T-02"}.issubset(table_numbers)

    t1 = next(table for table in data if table["tableNumber"] == "T-01")
    assert t1["capacity"] == 4
    assert t1["location"] == "Indoor"


def test_warden_can_get_tables(client, db):
    warden = create_user(db, "Warden", "warden@example.com")

    db.add(TableDAO(table_number="T-03", capacity=6, location="Indoor"))
    db.commit()

    response = client.get("/api/slots/tables", headers=auth_headers(warden))

    assert response.status_code == 200
    assert any(table["tableNumber"] == "T-03" for table in response.json())


def test_employee_can_get_times(client, db):
    employee = create_user(db, "Employee", "employee_times@example.com")

    slot = TimeSlotDAO(
        date=date(2099, 6, 15),
        start_time=time(12, 0),
        end_time=time(13, 0),
        meal_type="Lunch",
        status="OPEN",
    )
    db.add(slot)
    db.commit()

    response = client.get("/api/slots/times", headers=auth_headers(employee))

    assert response.status_code == 200
    data = response.json()

    assert isinstance(data, list)
    assert any(
        item["startTime"] == "12:00:00" or item["startTime"] == "12:00"
        for item in data
    )


def test_warden_can_get_times(client, db):
    warden = create_user(db, "Warden", "warden_times@example.com")

    slot = TimeSlotDAO(
        date=date(2099, 6, 16),
        start_time=time(14, 0),
        end_time=time(15, 0),
        meal_type="Lunch",
        status="OPEN",
    )
    db.add(slot)
    db.commit()

    response = client.get("/api/slots/times", headers=auth_headers(warden))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_hiker_cannot_get_tables_or_times(client, db):
    hiker = create_user(db, "Hiker", "hiker@example.com")
    headers = auth_headers(hiker)

    tables_response = client.get("/api/slots/tables", headers=headers)
    times_response = client.get("/api/slots/times", headers=headers)

    assert tables_response.status_code == 403
    assert times_response.status_code == 403


def test_unauthenticated_user_cannot_get_tables_or_times(client):
    tables_response = client.get("/api/slots/tables")
    times_response = client.get("/api/slots/times")

    assert tables_response.status_code == 401
    assert times_response.status_code == 401