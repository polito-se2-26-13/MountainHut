"""Integration tests for MH-12: Monitor Occupancy."""

from datetime import date, time, timedelta
import pytest
from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import TimeSlotDAO, SlotTableDAO
from server.models.DAO.reservation import (
    ReservationDAO,
    ReservationTableAssignmentDAO,
)
from server.models.DAO.user import UserDAO
from server.models.enum.reservation_status import ReservationStatus
from server.models.enum.slot_status import SlotStatus
from server.models.enum.user_type import UserType
from server.service.auth_service import generate_token


def create_employee(db, email="employee_occupancy@test.com"):
    """Create and persist an employee for authenticated API requests."""
    employee = UserDAO(
        email=email,
        password_hash="dummy",
        first_name="Employee",
        last_name="Test",
        role=UserType.EMPLOYEE.value,
    )
    db.add(employee)
    db.flush()
    return employee


def create_slot(db, slot_date, start=time(12, 0), end=time(13, 0)):
    """Create and persist a time slot."""
    slot = TimeSlotDAO(
        date=slot_date,
        start_time=start,
        end_time=end,
        meal_type="Lunch",
        status=SlotStatus.OPEN.value,
    )
    db.add(slot)
    db.flush()
    return slot


def employee_headers(employee):
    """Generate authentication headers for an employee."""
    return {
        "Authorization": f"Bearer {generate_token(employee)}"
    }



def test_occupancy_filters_slots_by_date(client, db):
    """Only slots on the requested date should be returned with real occupancy data."""

    target_date = date.today() + timedelta(days=7)
    other_date = date.today() + timedelta(days=8)

    employee = create_employee(db)

    hiker = UserDAO(
        email="hiker_occupancy@test.com",
        password_hash="dummy",
        first_name="Alice",
        last_name="Walker",
        role=UserType.HIKER.value,
    )

    table1 = TableDAO(
        table_number="OCC-T1",
        capacity=6,
        location="Main Hall",
    )

    table2 = TableDAO(
        table_number="OCC-T2",
        capacity=4,
        location="Terrace",
    )

    db.add_all([hiker, table1, table2])
    db.flush()

    slot1 = create_slot(db, target_date)
    slot2 = create_slot(db, other_date)

    slot_table1 = SlotTableDAO(
        slot_id=slot1.id,
        table_id=table1.id,
        available_seats=6,
        is_available=True,
    )

    slot_table2 = SlotTableDAO(
        slot_id=slot2.id,
        table_id=table2.id,
        available_seats=4,
        is_available=True,
    )

    db.add_all([slot_table1, slot_table2])
    db.flush()

    reservation = ReservationDAO(
        user_id=hiker.id,
        slot_id=slot1.id,
        party_size=3,
        contact_name="Alice Walker",
        contact_email="alice@test.com",
        status=ReservationStatus.CONFIRMED.value,
    )

    db.add(reservation)
    db.flush()

    assignment = ReservationTableAssignmentDAO(
        reservation_id=reservation.id,
        slot_table_id=slot_table1.id,
        assigned_seats=3,
    )

    db.add(assignment)
    db.commit()

    response = client.get(
        f"/api/slots/occupancy?date={target_date.isoformat()}",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1

    occupancy = data[0]

    assert occupancy["slot_id"] == slot1.id
    assert occupancy["date"] == target_date.isoformat()

    assert occupancy["total_capacity"] == 6
    assert occupancy["reserved_seats"] == 3
    assert occupancy["remaining_seats"] == 3

    assert occupancy["tables"] == [
        {
            "table_number": "OCC-T1",
            "capacity": 6,
            "occupied_seats": 3,
            "free_seats": 3,
            "location": "Main Hall",
        }
    ]



def test_get_all_slots_occupancy_without_date(client, db):
    """All time slots should be returned when no date is provided."""

    employee = create_employee(db)

    slot1 = create_slot(
        db,
        date.today() + timedelta(days=10),
    )

    slot2 = create_slot(
        db,
        date.today() + timedelta(days=11),
        start=time(18, 0),
        end=time(19, 0),
    )

    db.commit()

    response = client.get(
        "/api/slots/occupancy",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    returned_ids = {item["slot_id"] for item in data}

    assert slot1.id in returned_ids
    assert slot2.id in returned_ids
    assert len(data) == 2


def test_get_slots_occupancy_returns_empty_list(client, db):
    """An empty list should be returned when no slots exist on the requested date."""

    employee = create_employee(db)

    target_date = date(2099, 1, 1)

    db.commit()

    response = client.get(
        f"/api/slots/occupancy?date={target_date.isoformat()}",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_single_slot_occupancy(client, db):
    """Occupancy of one specific slot should be returned correctly."""

    employee = create_employee(db)

    table = TableDAO(
        table_number="SINGLE-OCC-T1",
        capacity=6,
        location="Main Hall",
    )

    db.add(table)
    db.flush()

    slot = create_slot(
        db,
        date.today() + timedelta(days=15),
    )

    slot_table = SlotTableDAO(
        slot_id=slot.id,
        table_id=table.id,
        available_seats=6,
        is_available=True,
    )

    db.add(slot_table)
    db.commit()

    response = client.get(
        f"/api/slots/{slot.id}/occupancy",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["slot_id"] == slot.id
    assert data["total_capacity"] == 6
    assert data["reserved_seats"] == 0
    assert data["remaining_seats"] == 6

    assert data["tables"] == [
        {
            "table_number": "SINGLE-OCC-T1",
            "capacity": 6,
            "occupied_seats": 0,
            "free_seats": 6,
            "location": "Main Hall",
        }
    ]
@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/slots/occupancy",
        "/api/slots/1/occupancy",
    ],
)
def test_occupancy_requires_authentication(client, endpoint):
    """Unauthenticated users should not access occupancy endpoints."""

    response = client.get(endpoint)

    assert response.status_code == 401

@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/slots/occupancy",
        "/api/slots/1/occupancy",
    ],
)
def test_hiker_cannot_access_occupancy(client, db, endpoint):
    """Hikers should not access employee occupancy endpoints."""

    hiker = UserDAO(
        email="hiker_permission@test.com",
        password_hash="dummy",
        first_name="Alice",
        last_name="Walker",
        role=UserType.HIKER.value,
    )

    db.add(hiker)
    db.commit()

    headers = {
        "Authorization": f"Bearer {generate_token(hiker)}"
    }

    response = client.get(endpoint, headers=headers)

    assert response.status_code == 403

def test_warden_can_access_occupancy(client, db):
    """Wardens should be allowed to access occupancy endpoints."""

    warden = UserDAO(
        email="warden_occupancy@test.com",
        password_hash="dummy",
        first_name="Warden",
        last_name="Test",
        role=UserType.WARDEN.value,
    )

    db.add(warden)
    db.commit()

    headers = {
        "Authorization": f"Bearer {generate_token(warden)}"
    }

    response = client.get(
        "/api/slots/occupancy",
        headers=headers,
    )

    assert response.status_code == 200