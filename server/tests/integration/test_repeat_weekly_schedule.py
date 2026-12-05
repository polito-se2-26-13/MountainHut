"""Integration tests for MH-09: Repeat a weekly schedule."""

from datetime import date, time, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from server.config.config import ROUTES
from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.table import TableDAO
from server.models.DAO.time_slot import SlotTableDAO, TimeSlotDAO
from server.models.DAO.user import UserDAO
from server.models.DTO.slot_dto import SlotCreation
from server.models.enum.reservation_status import ReservationStatus
from server.service.auth_service import generate_token


COPY_WEEK_URL = f"{ROUTES['SLOT']}/copy-week"


def get_next_week_monday():
    """Return the Monday of the next calendar week in Italian local time."""
    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    return today + timedelta(days=7 - today.weekday())


def create_employee(db):
    """Create an employee and return their authorization headers."""
    employee = UserDAO(
        email="employee@example.com",
        password_hash="x",
        first_name="Employee",
        last_name="Test",
        role="Employee",
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)

    return {
        "Authorization": f"Bearer {generate_token(employee)}"
    }


def create_hiker(db):
    """Create a hiker and return their authorization headers."""
    hiker = UserDAO(
        email="hiker@example.com",
        password_hash="x",
        first_name="Hiker",
        last_name="Test",
        role="Hiker",
    )
    db.add(hiker)
    db.commit()
    db.refresh(hiker)

    return {
        "Authorization": f"Bearer {generate_token(hiker)}"
    }


def make_slot(slot_date, start_time=time(12, 0), end_time=time(13, 0),
              table_number="MH09-T1", seats=4):
    """Build one slot for the copy-week API request."""
    return {
        "date": slot_date.isoformat(),
        "startTime": start_time.strftime("%H:%M"),
        "endTime": end_time.strftime("%H:%M"),
        "mealType": "Lunch",
        "tables": [
            {
                "tableNumber": table_number,
                "seats": seats,
            }
        ],
    }


def create_existing_slot(db, slot_date, table_number, seats=4):
    """Insert an existing slot and its table directly into the test database."""
    slot = TimeSlotDAO(
        date=slot_date,
        start_time=time(10, 0),
        end_time=time(11, 0),
        meal_type="Lunch",
        status="OPEN",
    )
    db.add(slot)
    db.flush()

    table = TableDAO(
        table_number=table_number,
        capacity=seats,
    )
    db.add(table)
    db.flush()

    slot_table = SlotTableDAO(
        slot_id=slot.id,
        table_id=table.id,
        available_seats=seats,
        is_available=True,
    )
    db.add(slot_table)
    db.commit()

    return slot.id


def create_confirmed_reservation(db, slot_id):
    """Insert a confirmed reservation for an existing slot."""
    hiker = UserDAO(
        email="reserved_hiker@example.com",
        password_hash="x",
        first_name="Reserved",
        last_name="Hiker",
        role="Hiker",
    )
    db.add(hiker)
    db.flush()

    reservation = ReservationDAO(
        user_id=hiker.id,
        slot_id=slot_id,
        party_size=2,
        contact_name="Reserved Hiker",
        contact_email="reserved@example.com",
        status=ReservationStatus.CONFIRMED.value,
    )
    db.add(reservation)
    db.commit()

    return reservation.id


def get_slots_in_week(db, week_start):
    """Return all slots belonging to the specified calendar week."""
    week_end = week_start + timedelta(days=6)

    return (
        db.query(TimeSlotDAO)
        .filter(
            TimeSlotDAO.date >= week_start,
            TimeSlotDAO.date <= week_end,
        )
        .order_by(TimeSlotDAO.date, TimeSlotDAO.start_time)
        .all()
    )


def test_employee_can_copy_weekly_schedule(client, db):
    """An employee can create a schedule for the next week."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    payload = [
        make_slot(monday, table_number="MH09-MON"),
        make_slot(
            monday + timedelta(days=1),
            table_number="MH09-TUE",
        ),
        make_slot(
            monday + timedelta(days=2),
            table_number="MH09-WED",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["slotAdded"] == 3

    saved_slots = get_slots_in_week(db, monday)

    assert len(saved_slots) == 3
    assert [slot.date for slot in saved_slots] == [
        monday,
        monday + timedelta(days=1),
        monday + timedelta(days=2),
    ]


def test_copy_week_replaces_existing_schedule_without_reservations(client, db):
    """An existing target-week schedule is completely replaced if it has no reservations."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    old_slot_id = create_existing_slot(
        db,
        monday,
        table_number="MH09-OLD",
    )

    payload = [
        make_slot(
            monday,
            table_number="MH09-NEW",
            seats=6,
        ),
        make_slot(
            monday + timedelta(days=1),
            table_number="MH09-TUE",
            seats=4,
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["slotAdded"] == 2

    saved_slots = get_slots_in_week(db, monday)

    assert len(saved_slots) == 2

    saved_table_names = {
        slot_table.table.table_number
        for slot in saved_slots
        for slot_table in slot.slot_tables
    }

    assert saved_table_names == {
        "MH09-NEW",
        "MH09-TUE",
    }


def test_copy_week_does_not_modify_source_week(client, db):
    """Copying a schedule into the target week does not change the source week."""
    headers = create_employee(db)
    target_monday = get_next_week_monday()
    source_monday = target_monday - timedelta(days=7)

    source_slot_id = create_existing_slot(
        db,
        source_monday,
        table_number="MH09-SOURCE",
    )

    payload = [
        make_slot(
            target_monday,
            table_number="MH09-COPIED",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201

    source_slot = db.get(TimeSlotDAO, source_slot_id)

    assert source_slot is not None
    assert source_slot.date == source_monday
    assert source_slot.slot_tables[0].table.table_number == "MH09-SOURCE"


def test_copy_week_is_rejected_when_target_week_has_confirmed_reservation(
    client, db
):
    """A confirmed reservation prevents replacing the target week's schedule."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    old_slot_id = create_existing_slot(
        db,
        monday,
        table_number="MH09-BOOKED",
    )
    create_confirmed_reservation(db, old_slot_id)

    payload = [
        make_slot(
            monday,
            table_number="MH09-NEW",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 409

    # The original slot must remain in the database.
    old_slot = db.get(TimeSlotDAO, old_slot_id)
    assert old_slot is not None
    assert old_slot.date == monday

    saved_slots = get_slots_in_week(db, monday)
    assert len(saved_slots) == 1
    assert saved_slots[0].id == old_slot_id


def test_copy_week_can_replace_schedule_with_cancelled_reservation(
    client, db
):
    """A cancelled reservation does not prevent replacing the target week."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    old_slot_id = create_existing_slot(
        db,
        monday,
        table_number="MH09-CANCELLED",
    )
    create_confirmed_reservation(db, old_slot_id)

    # Change the reservation status to CANCELLED.
    reservation = (
        db.query(ReservationDAO)
        .filter_by(slot_id=old_slot_id)
        .first()
    )
    reservation.status = ReservationStatus.CANCELLED.value
    db.commit()

    payload = [
        make_slot(
            monday,
            table_number="MH09-REPLACEMENT",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["slotAdded"] == 1

    saved_slots = get_slots_in_week(db, monday)

    assert len(saved_slots) == 1
    assert saved_slots[0].slot_tables[0].table.table_number == "MH09-REPLACEMENT"


def test_copy_week_rejects_empty_schedule(client, db):
    """The API rejects an empty list because it cannot identify the target week."""
    headers = create_employee(db)

    response = client.post(
        COPY_WEEK_URL,
        json=[],
        headers=headers,
    )

    assert response.status_code == 422


def test_copy_week_rejects_slots_from_different_weeks(client, db):
    """All submitted slots must belong to the same target week."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    payload = [
        make_slot(
            monday,
            table_number="MH09-WEEK1",
        ),
        make_slot(
            monday + timedelta(days=7),
            table_number="MH09-WEEK2",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422
    assert get_slots_in_week(db, monday) == []


def test_copy_week_rejects_overlapping_slots_on_same_day(client, db):
    """Two slots on the same day cannot overlap."""
    headers = create_employee(db)
    monday = get_next_week_monday()

    payload = [
        make_slot(
            monday,
            start_time=time(12, 0),
            end_time=time(14, 0),
            table_number="MH09-OVERLAP1",
        ),
        make_slot(
            monday,
            start_time=time(13, 0),
            end_time=time(15, 0),
            table_number="MH09-OVERLAP2",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 409
    assert get_slots_in_week(db, monday) == []


def test_hiker_cannot_copy_weekly_schedule(client, db):
    """A hiker does not have permission to copy a weekly schedule."""
    headers = create_hiker(db)
    monday = get_next_week_monday()

    payload = [
        make_slot(
            monday,
            table_number="MH09-HIKER",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
        headers=headers,
    )

    assert response.status_code == 403
    assert get_slots_in_week(db, monday) == []


def test_unauthenticated_user_cannot_copy_weekly_schedule(client, db):
    """A request without an access token is rejected."""
    monday = get_next_week_monday()

    payload = [
        make_slot(
            monday,
            table_number="MH09-UNAUTH",
        ),
    ]

    response = client.post(
        COPY_WEEK_URL,
        json=payload,
    )

    assert response.status_code == 401
    assert get_slots_in_week(db, monday) == []