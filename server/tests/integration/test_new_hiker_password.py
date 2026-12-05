"""Integration tests for MH-117: New hiker account and password."""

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


def add_employee(db):
    """Create an employee and return the authorization header."""
    employee = UserDAO(
        email="employee.mh117@example.com",
        password_hash="dummy",
        first_name="Employee",
        last_name="Test",
        phone="+393401112233",
        role=UserType.EMPLOYEE.value,
    )

    db.add(employee)
    db.commit()
    db.refresh(employee)

    return {
        "Authorization": f"Bearer {generate_token(employee)}"
    }


def add_slot(db, status=SlotStatus.OPEN.value):
    """Create an available slot with enough seats."""
    slot_date = date.today() + timedelta(days=7)

    slot = TimeSlotDAO(
        date=slot_date,
        start_time=time(12, 0),
        end_time=time(13, 0),
        meal_type="Lunch",
        status=status,
    )

    table = TableDAO(
        table_number=f"MH117-{slot_date}",
        capacity=10,
        location="Main Hall",
    )

    db.add_all([slot, table])
    db.flush()

    slot_table = SlotTableDAO(
        slot_id=slot.id,
        table_id=table.id,
        available_seats=10,
        is_available=True,
    )

    db.add(slot_table)
    db.commit()
    db.refresh(slot)

    return slot


def new_hiker_request(slot_id):
    """Return a valid NEW hiker booking request."""
    return {
        "slot_id": slot_id,
        "party_size": 2,
        "hiker_type": "New",
        "contact_name": "Alice Walker",
        "contact_email": "new.hiker.mh117@example.com",
        "contact_phone": "+393401112233",
        "special_requirements": [],
        "user_info": {
            "email": "new.hiker.mh117@example.com",
            "firstName": "Alice",
            "lastName": "Walker",
            "phone": "+393401112233",
            "emergencyContact": None,
        },
    }


def test_new_hiker_account_is_created_with_generated_password(
    client, db, monkeypatch
):
    """A new hiker receives an account and a generated password."""

    employee = add_employee(db)
    slot = add_slot(db)

    # Prevent the password email from being sent externally.
    monkeypatch.setattr(
        "server.controllers.reservation_controller.send_password_to_user_email",
        lambda *args, **kwargs: {"status": "SENT"},
    )

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json=new_hiker_request(slot.id),
    )

    assert response.status_code == 201, response.text

    booking = response.json()

    generated_password = booking["generated_password"]

    assert generated_password
    assert len(generated_password) >= 8
    assert booking["user_id"] is not None

    saved_user = db.get(UserDAO, booking["user_id"])

    assert saved_user is not None
    assert saved_user.email == "new.hiker.mh117@example.com"
    assert saved_user.first_name == "Alice"
    assert saved_user.last_name == "Walker"
    assert saved_user.role == UserType.HIKER.value

    # The database stores a hash, not the plain-text password.
    assert saved_user.password_hash != generated_password

    # A newly created hiker must complete the first-login flow.
    assert saved_user.first_login is True

    saved_booking = db.get(ReservationDAO, booking["id"])

    assert saved_booking is not None
    assert saved_booking.user_id == saved_user.id
    assert saved_booking.slot_id == slot.id


def test_new_hiker_account_is_deleted_if_booking_fails(
    client, db
):
    """A newly created account is deleted if the booking fails."""

    employee = add_employee(db)

    closed_slot = add_slot(
        db,
        status=SlotStatus.CLOSED.value,
    )

    email = "failed.new.hiker.mh117@example.com"

    request_data = new_hiker_request(closed_slot.id)
    request_data["contact_email"] = email
    request_data["user_info"]["email"] = email

    response = client.post(
        "/api/reservations/for-hiker",
        headers=employee,
        json=request_data,
    )

    assert response.status_code == 409, response.text

    # The account created before the slot check must be removed.
    saved_user = (
        db.query(UserDAO)
        .filter_by(email=email)
        .first()
    )

    assert saved_user is None

    assert db.query(ReservationDAO).count() == 0
