"""Integration tests of the lists of tables and service times that the slot page reads (MH-100)."""
import pytest

from server.models.DAO.table import TableDAO
from test_slots import DAY, login_as, slot


@pytest.mark.parametrize("role", ["Employee", "Warden"])
def test_the_staff_reads_every_table_with_its_seats_and_area(client, db, role):
    db.add_all([TableDAO(table_number="T1", capacity=4, location="Indoor"),
                TableDAO(table_number="T2", capacity=2, location="Terrace")])
    db.commit()

    response = client.get("/api/slots/tables", headers=login_as(db, role))

    assert response.status_code == 200
    tables = sorted((table["tableNumber"], table["capacity"], table["location"]) for table in response.json())
    assert tables == [("T1", 4, "Indoor"), ("T2", 2, "Terrace")]


@pytest.mark.parametrize("role", ["Employee", "Warden"])
def test_the_staff_reads_every_service_time_with_its_tables(client, db, role):
    headers = login_as(db, role)
    created = client.post("/api/slots", json=slot([("T1", 4), ("T2", 2)], mealType="Lunch"), headers=headers).json()

    response = client.get("/api/slots/times", headers=headers)

    assert response.status_code == 200
    assert response.json() == [{"id": created["slotId"], "date": DAY, "startTime": "12:00", "endTime": "13:00",
                                "mealType": "Lunch", "tableCount": 2}]


@pytest.mark.parametrize("role, status", [("Hiker", 403), (None, 401)])
@pytest.mark.parametrize("path", ["/api/slots/tables", "/api/slots/times"])
def test_only_the_staff_reads_the_lists(client, db, role, status, path):
    headers = login_as(db, role) if role else {}

    assert client.get(path, headers=headers).status_code == status
