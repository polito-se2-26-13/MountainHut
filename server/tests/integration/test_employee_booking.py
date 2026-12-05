"""Integration tests for MH-116: Employee booking for a hiker."""

from datetime import date, time, timedelta

from server.models.DAO import (
    ReservationDAO,
    SlotTableDAO,
    TableDAO,
    TimeSlotDAO,
    UserDAO,
)
from server.models.enum.slot_status import SlotStatus
from server.models.enum.user_type import UserType
from server.service.auth_service import generate_token


def add_user(db, email, role, first_name="Test", last_name="User"):
    """Create a user and return the database object."""
    user = UserDAO(
        email=email,
        password_hash="dummy",
        first_name=first_name,
        last_name=last_name,
        phone="+393401112233",
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def staff_headers(db):
    """Create an employee and return the authorization header."""
    employee = add_user(
        db,
        "employee.mh116@example.com",
        UserType.EMPLOYEE.value,
        "Employee",
        "Test",
    )
    return {
        "Authorization": f"Bearer {generate_token(employee)}"
    }


def add_slot(db, capacity=10, days_ahead=7, status=SlotStatus.OPEN.value):
    """Create a time slot with one physical table."""
    slot_date = date.today() + timedelta(days=days_ahead)

    slot = TimeSlotDAO(
        date=slot_date,
        start_time=time(12, 0),
        end_time=time(13, 0),
        meal_type="Lunch",
        status=status,
    )

    table = TableDAO(
        table_number=f"MH116-{slot_date}",
        capacity=capacity,
        location="Main Hall",
    )

    db.add_all([slot, table])
    db.flush()

    slot_table = SlotTableDAO(
        slot_id=slot.id,
        table_id=table.id,
        available_seats=capacity,
        is_available=True,
    )

    db.add(slot_table)
    db.commit()
    db.refresh(slot)

    return slot


def test_employee_can_book_for_existing_hiker(client, db):
    """An employee can create a booking for an existing hiker."""

    employee = staff_headers(db)

    hiker = add_user(
        db,
        "existing.mh116@example.com",
        UserType.HIKER.value,
        "Alice",
        "Walker",
    )

    slot = add_slot(db)

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json={
            "slot_id": slot.id,
            "party_size": 2,
            "hiker_type": "Present",
            "contact_name": "Alice Walker",
            "contact_email": hiker.email,
            "contact_phone": hiker.phone,
            "special_requirements": [],
            "user_info": {
                "id": hiker.id,
            },
        },
    )

    assert response.status_code == 201, response.text

    booking = response.json()

    assert booking["user_id"] == hiker.id
    assert booking["slot_id"] == slot.id
    assert booking["party_size"] == 2
    assert booking["booking_reference"]
    assert booking["generated_password"] is None

    saved = db.get(ReservationDAO, booking["id"])

    assert saved is not None
    assert saved.user_id == hiker.id
    assert saved.slot_id == slot.id
    assert saved.party_size == 2


def test_employee_can_book_for_temporary_hiker_without_email(
    client, db
):
    """A temporary hiker can book without an account or email."""

    employee = staff_headers(db)
    slot = add_slot(db)

    users_before = db.query(UserDAO).count()

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json={
            "slot_id": slot.id,
            "party_size": 2,
            "hiker_type": "Temporary",
            "contact_name": "Temporary Guest",
            "contact_email": None,
            "contact_phone": "+393401112233",
            "special_requirements": [],
            "user_info": None,
        },
    )

    assert response.status_code == 201, response.text

    booking = response.json()

    assert booking["user_id"] is None
    assert booking["contact_name"] == "Temporary Guest"
    assert booking["contact_email"] is None
    assert booking["generated_password"] is None

    saved = db.get(ReservationDAO, booking["id"])

    assert saved is not None
    assert saved.user_id is None
    assert saved.contact_email is None

    assert db.query(UserDAO).count() == users_before


def test_staff_booking_is_rejected_without_authentication(client, db):
    """An unauthenticated request cannot create a staff booking."""

    slot = add_slot(db)

    response = client.post(
        "/api/reservations/for-hiker",
        json={
            "slot_id": slot.id,
            "party_size": 2,
            "hiker_type": "Temporary",
            "contact_name": "Guest",
            "special_requirements": [],
        },
    )

    assert response.status_code == 401
    assert db.query(ReservationDAO).count() == 0


def test_hiker_cannot_use_staff_booking_endpoint(client, db):
    """A normal hiker cannot access the staff booking endpoint."""

    hiker = add_user(
        db,
        "regular.mh116@example.com",
        UserType.HIKER.value,
    )

    slot = add_slot(db)

    headers = {
        "Authorization": f"Bearer {generate_token(hiker)}"
    }

    response = client.post(
        "/api/reservations/for-hiker",
        headers=headers,
        json={
            "slot_id": slot.id,
            "party_size": 2,
            "hiker_type": "Temporary",
            "contact_name": "Guest",
            "special_requirements": [],
        },
    )

    assert response.status_code == 403
    assert db.query(ReservationDAO).count() == 0


def test_staff_booking_is_rejected_when_slot_is_closed(client, db):
    """A staff booking cannot use a closed time slot."""

    employee = staff_headers(db)

    slot = add_slot(
        db,
        status=SlotStatus.CLOSED.value,
    )

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json={
            "slot_id": slot.id,
            "party_size": 2,
            "hiker_type": "Temporary",
            "contact_name": "Guest",
            "special_requirements": [],
        },
    )

    assert response.status_code == 409, response.text
    assert db.query(ReservationDAO).count() == 0


def test_staff_booking_is_rejected_when_capacity_is_insufficient(
    client, db
):
    """A booking cannot exceed the remaining free seats."""

    employee = staff_headers(db)
    slot = add_slot(db, capacity=2)

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json={
            "slot_id": slot.id,
            "party_size": 3,
            "hiker_type": "Temporary",
            "contact_name": "Guest",
            "special_requirements": [],
        },
    )

    assert response.status_code == 409, response.text
    assert db.query(ReservationDAO).count() == 0
