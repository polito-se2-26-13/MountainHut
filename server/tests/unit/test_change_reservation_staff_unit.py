"""Unit tests of MH-13, the change of a reservation by the hut staff: update_reservation_staff of the
ReservationController, with the repository and the emails replaced, so that only its rules run.
The staff changes a booking until the start of its slot."""
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest

from server.controllers import reservation_controller as rc
from server.models.DTO.reservation_dto import ReservationUpdateStaff, SpecialRequirementDTOStaff
from server.models.enum.reservation_status import ReservationStatus
from server.models.enum.slot_status import SlotStatus
from server.models.error.conflict_error import ConflictError
from server.models.error.notfound_error import NotFoundError

REFERENCE = "MH-TEST-001"


def a_slot(**over):
    """A slot open next week at lunch, unless the test says otherwise."""
    defaults = dict(id=1, status=SlotStatus.OPEN, date=date.today() + timedelta(days=7),
                    start_time=time(12, 0), end_time=time(13, 0))
    return SimpleNamespace(**{**defaults, **over})


def a_booking(slot=None, party_size=2, requirements=(), status=ReservationStatus.CONFIRMED.value, user_id=7):
    slot = slot or a_slot()
    return SimpleNamespace(id=1, booking_reference=REFERENCE, slot=slot, slot_id=slot.id, party_size=party_size,
                           requirements=list(requirements), user_id=user_id, status=status)


def a_change(slot_id=1, party_size=2, requirements=()):
    """The body the page Manage reservations sends, always with the whole requirements list."""
    return ReservationUpdateStaff(slot_id=slot_id, party_size=party_size,
                                  special_requirements=[SpecialRequirementDTOStaff(**r) for r in requirements])


@pytest.fixture
def staff(monkeypatch):
    """The controller with the booking MH-TEST-001 read back from the repository, and a mail that is recorded."""
    controller = rc.ReservationController()
    repo = MagicMock(
        get_reservation_by_reference=AsyncMock(return_value=(a_booking(), [])),
        get_time_slot=AsyncMock(return_value=a_slot(id=2)),
        get_reservation_confirmed=AsyncMock(return_value=None),
        transaction_update_reservation=AsyncMock(),
        searchReservation=AsyncMock(return_value=["the booking as it is now"]),
    )
    controller.repo = repo
    mail = MagicMock()
    monkeypatch.setattr(rc, "confirm_by_mail", mail)
    return controller, repo, mail


async def test_an_unknown_reference_is_not_found(staff):
    controller, repo, _ = staff
    repo.get_reservation_by_reference.return_value = (None, [])

    with pytest.raises(NotFoundError, match="not found reservation"):
        await controller.update_reservation_staff("MH-NOPE", a_change(), None)
    repo.transaction_update_reservation.assert_not_awaited()


async def test_only_a_confirmed_booking_can_be_changed(staff):
    controller, repo, _ = staff
    repo.get_reservation_by_reference.return_value = (a_booking(status=ReservationStatus.CANCELLED.value), [])

    with pytest.raises(ConflictError, match="only confirmed bookings can be changed"):
        await controller.update_reservation_staff(REFERENCE, a_change(party_size=3), None)
    repo.transaction_update_reservation.assert_not_awaited()


async def test_a_booking_whose_slot_has_started_cannot_change(staff):
    controller, repo, _ = staff
    # the meal has just started, one minute ago
    started_at = datetime.now(ZoneInfo("Europe/Rome")) - timedelta(minutes=1)
    started = a_slot(date=started_at.date(), start_time=started_at.time())
    repo.get_reservation_by_reference.return_value = (a_booking(slot=started), [])

    with pytest.raises(ConflictError, match="before the start of the slot"):
        await controller.update_reservation_staff(REFERENCE, a_change(party_size=3), None)
    repo.transaction_update_reservation.assert_not_awaited()


async def test_the_booking_is_changed_and_the_new_details_are_returned(staff):
    controller, repo, _ = staff

    result = await controller.update_reservation_staff(REFERENCE, a_change(party_size=4), None)

    repo.transaction_update_reservation.assert_awaited_once_with(1, 1, 4, [])
    # the answer is the booking read back, so it shows the details as they are now
    assert result == "the booking as it is now"
    assert repo.searchReservation.await_args.args[0].bookingReference == REFERENCE


async def test_a_booking_moves_to_another_slot_and_checks_the_new_one(staff):
    controller, repo, _ = staff

    await controller.update_reservation_staff(REFERENCE, a_change(slot_id=2), None)

    # the two-hours rule of the hikers is skipped, the new slot is still checked and the one-per-slot rule too
    repo.get_time_slot.assert_awaited_once_with(2)
    repo.get_reservation_confirmed.assert_awaited_once_with(7, 2)
    repo.transaction_update_reservation.assert_awaited_once_with(1, 2, 2, [])


async def test_a_booking_cannot_move_to_a_closed_slot(staff):
    controller, repo, _ = staff
    repo.get_time_slot.return_value = a_slot(id=2, status=SlotStatus.CLOSED)

    with pytest.raises(ConflictError, match="time slot is not open"):
        await controller.update_reservation_staff(REFERENCE, a_change(slot_id=2), None)
    repo.transaction_update_reservation.assert_not_awaited()


async def test_a_booking_on_a_closed_slot_cannot_change(staff):
    controller, repo, _ = staff
    repo.get_reservation_by_reference.return_value = (a_booking(slot=a_slot(status=SlotStatus.CLOSED)), [])

    with pytest.raises(ConflictError, match="time slot is not open"):
        await controller.update_reservation_staff(REFERENCE, a_change(party_size=3), None)
    repo.transaction_update_reservation.assert_not_awaited()


async def test_a_new_party_size_is_notified_by_email(staff):
    controller, repo, mail = staff

    await controller.update_reservation_staff(REFERENCE, a_change(party_size=4), None)

    # confirm_by_mail(res, background_tasks, changed=True), and only once
    mail.assert_called_once()
    assert mail.call_args.kwargs["changed"] is True


async def test_new_requirements_reach_the_repository_and_are_notified_by_email(staff):
    controller, repo, mail = staff
    repo.get_reservation_by_reference.return_value = (
        a_booking(requirements=[SimpleNamespace(description="gluten allergy", has_allergy=True)]), [])

    change = a_change(requirements=[{"description": "gluten allergy", "has_allergy": True},
                                    {"description": "vegan menu", "has_allergy": False}])
    await controller.update_reservation_staff(REFERENCE, change, None)

    # the whole list the page sent is the one the repository is asked to store, and the hiker is told about it
    repo.transaction_update_reservation.assert_awaited_once_with(1, 1, 2, change.special_requirements)
    mail.assert_called_once()
    assert mail.call_args.kwargs["changed"] is True


async def test_a_change_of_the_slot_is_notified_by_email(staff):
    controller, repo, mail = staff

    await controller.update_reservation_staff(REFERENCE, a_change(slot_id=2), None)

    mail.assert_called_once()
    assert mail.call_args.kwargs["changed"] is True


async def test_an_unchanged_booking_is_not_notified(staff):
    # the page sends the whole booking back: a send without changes must not mail the hiker again
    controller, repo, mail = staff
    repo.get_reservation_by_reference.return_value = (
        a_booking(party_size=2, requirements=[SimpleNamespace(description="gluten allergy", has_allergy=True)]), [])

    await controller.update_reservation_staff(
        REFERENCE, a_change(party_size=2, requirements=[{"description": "gluten allergy", "has_allergy": True}]), None)

    mail.assert_not_called()
