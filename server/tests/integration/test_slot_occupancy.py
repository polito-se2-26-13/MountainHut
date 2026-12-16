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
    """Unauthenticated users should receive 401."""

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
    """Hikers should receive 403 when accessing occupancy endpoints."""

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
    """Wardens should be allowed to access both occupancy endpoints."""

    warden = UserDAO(
        email="warden_occupancy@test.com",
        password_hash="dummy",
        first_name="Warden",
        last_name="Test",
        role=UserType.WARDEN.value,
    )

    db.add(warden)
    db.flush()

    slot = create_slot(
        db,
        date.today() + timedelta(days=20),
    )
    db.commit()

    headers = {
        "Authorization": f"Bearer {generate_token(warden)}"
    }

    # Test all slots occupancy
    response = client.get(
        "/api/slots/occupancy",
        headers=headers,
    )
    assert response.status_code == 200

    # Test single slot occupancy
    response = client.get(
        f"/api/slots/{slot.id}/occupancy",
        headers=headers,
    )
    assert response.status_code == 200

def test_cancelled_reservation_does_not_count_as_occupancy(client, db):
    """Cancelled reservations should not count towards slot occupancy."""

    employee = create_employee(db)

    hiker1 = UserDAO(
        email="confirmed@test.com",
        password_hash="dummy",
        first_name="Alice",
        last_name="Confirmed",
        role=UserType.HIKER.value,
    )

    hiker2 = UserDAO(
        email="cancelled@test.com",
        password_hash="dummy",
        first_name="Bob",
        last_name="Cancelled",
        role=UserType.HIKER.value,
    )

    table = TableDAO(
        table_number="CANCEL-T1",
        capacity=6,
        location="Main Hall",
    )

    db.add_all([hiker1, hiker2, table])
    db.flush()

    slot = create_slot(db, date.today() + timedelta(days=25))

    slot_table = SlotTableDAO(
        slot_id=slot.id,
        table_id=table.id,
        available_seats=6,
        is_available=True,
    )

    db.add(slot_table)
    db.flush()

    confirmed = ReservationDAO(
        user_id=hiker1.id,
        slot_id=slot.id,
        party_size=3,
        contact_name="Alice Confirmed",
        contact_email="confirmed@test.com",
        status=ReservationStatus.CONFIRMED.value,
    )

    cancelled = ReservationDAO(
        user_id=hiker2.id,
        slot_id=slot.id,
        party_size=2,
        contact_name="Bob Cancelled",
        contact_email="cancelled@test.com",
        status=ReservationStatus.CANCELLED.value,
    )

    db.add_all([confirmed, cancelled])
    db.flush()

    db.add_all([
        ReservationTableAssignmentDAO(
            reservation_id=confirmed.id,
            slot_table_id=slot_table.id,
            assigned_seats=3,
        ),
        ReservationTableAssignmentDAO(
            reservation_id=cancelled.id,
            slot_table_id=slot_table.id,
            assigned_seats=2,
        ),
    ])

    db.commit()

    response = client.get(
        f"/api/slots/{slot.id}/occupancy",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_capacity"] == 6
    assert data["reserved_seats"] == 3
    assert data["remaining_seats"] == 3

    assert data["tables"][0]["occupied_seats"] == 3
    assert data["tables"][0]["free_seats"] == 3

def test_occupancy_calculates_multiple_tables(client, db):
    """Occupancy should correctly aggregate capacity across multiple tables."""

    employee = create_employee(db)

    hiker1 = UserDAO(
        email="multi1@test.com",
        password_hash="dummy",
        first_name="Alice",
        last_name="Test",
        role=UserType.HIKER.value,
    )

    hiker2 = UserDAO(
        email="multi2@test.com",
        password_hash="dummy",
        first_name="Bob",
        last_name="Test",
        role=UserType.HIKER.value,
    )

    table1 = TableDAO(
        table_number="MULTI-T1",
        capacity=6,
        location="Main Hall",
    )

    table2 = TableDAO(
        table_number="MULTI-T2",
        capacity=4,
        location="Terrace",
    )

    db.add_all([hiker1, hiker2, table1, table2])
    db.flush()

    slot = create_slot(db, date.today() + timedelta(days=26))

    slot_table1 = SlotTableDAO(
        slot_id=slot.id,
        table_id=table1.id,
        available_seats=6,
        is_available=True,
    )

    slot_table2 = SlotTableDAO(
        slot_id=slot.id,
        table_id=table2.id,
        available_seats=4,
        is_available=True,
    )

    db.add_all([slot_table1, slot_table2])
    db.flush()

    reservation1 = ReservationDAO(
        user_id=hiker1.id,
        slot_id=slot.id,
        party_size=3,
        contact_name="Alice Test",
        contact_email="multi1@test.com",
        status=ReservationStatus.CONFIRMED.value,
    )

    reservation2 = ReservationDAO(
        user_id=hiker2.id,
        slot_id=slot.id,
        party_size=2,
        contact_name="Bob Test",
        contact_email="multi2@test.com",
        status=ReservationStatus.CONFIRMED.value,
    )

    db.add_all([reservation1, reservation2])
    db.flush()

    db.add_all([
        ReservationTableAssignmentDAO(
            reservation_id=reservation1.id,
            slot_table_id=slot_table1.id,
            assigned_seats=3,
        ),
        ReservationTableAssignmentDAO(
            reservation_id=reservation2.id,
            slot_table_id=slot_table2.id,
            assigned_seats=2,
        ),
    ])

    db.commit()

    response = client.get(
        f"/api/slots/{slot.id}/occupancy",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_capacity"] == 10
    assert data["reserved_seats"] == 5
    assert data["remaining_seats"] == 5

    tables = {
        table["table_number"]: table
        for table in data["tables"]
    }

    assert tables["MULTI-T1"]["capacity"] == 6
    assert tables["MULTI-T1"]["occupied_seats"] == 3
    assert tables["MULTI-T1"]["free_seats"] == 3

    assert tables["MULTI-T2"]["capacity"] == 4
    assert tables["MULTI-T2"]["occupied_seats"] == 2
    assert tables["MULTI-T2"]["free_seats"] == 2

def test_unavailable_tables_are_excluded_from_occupancy(client, db):
    """Unavailable tables should not be included in slot occupancy."""

    employee = create_employee(db)

    # Create two physical tables
    available_table = TableDAO(
        table_number="AVAILABLE-T1",
        capacity=6,
        location="Main Hall",
    )

    unavailable_table = TableDAO(
        table_number="UNAVAILABLE-T2",
        capacity=4,
        location="Terrace",
    )

    db.add_all([available_table, unavailable_table])
    db.flush()

    # Create a time slot
    slot = create_slot(
        db,
        date.today() + timedelta(days=16),
    )

    # Configure one available table and one unavailable table
    slot_table_available = SlotTableDAO(
        slot_id=slot.id,
        table_id=available_table.id,
        available_seats=6,
        is_available=True,
    )

    slot_table_unavailable = SlotTableDAO(
        slot_id=slot.id,
        table_id=unavailable_table.id,
        available_seats=4,
        is_available=False,
    )

    db.add_all([
        slot_table_available,
        slot_table_unavailable,
    ])
    db.commit()

    # Request occupancy through the API
    response = client.get(
        f"/api/slots/{slot.id}/occupancy",
        headers=employee_headers(employee),
    )

    assert response.status_code == 200

    data = response.json()

    # Only the available table should count
    assert data["total_capacity"] == 6
    assert data["reserved_seats"] == 0
    assert data["remaining_seats"] == 6

    # The unavailable table should not appear in the response
    assert len(data["tables"]) == 1
    assert data["tables"][0]["table_number"] == "AVAILABLE-T1"
    assert data["tables"][0]["capacity"] == 6