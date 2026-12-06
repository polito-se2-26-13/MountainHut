"""Unit tests of the booking that the staff makes for a hiker (MH-07): create_reservation_for_hiker of the
ReservationController, with the repository, the accounts and the emails replaced, so that only its rules run."""
from datetime import date, time, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from server.controllers import reservation_controller as rc
from server.models.DTO.reservation_dto import ReservationHikerCreate
from server.models.DTO.user_dto import UserDetailReservationDTO
from server.models.enum.hiker_type import HikerType
from server.models.enum.reservation_status import ReservationStatus
from server.models.enum.slot_status import SlotStatus
from server.models.enum.user_type import UserType
from server.models.error.conflict_error import ConflictError
from server.models.error.notfound_error import NotFoundError

ALICE = {"email": "alice@example.com", "firstName": "Alice", "lastName": "Walker", "phone": "+393401112233"}
ANNA = SimpleNamespace(id=7, role=UserType.HIKER, email="anna@example.com")


def for_hiker(hiker_type, party_size=2, **user_info):
    """The body of the staff page for slot 1, without a contact email"""
    return ReservationHikerCreate(slot_id=1, party_size=party_size, hiker_type=hiker_type, contact_name="Alice Walker",
                                  user_info=UserDetailReservationDTO(**user_info) if user_info else None)


def saved(controller):
    """The booking that the controller gave to the repository to save"""
    return controller.repo.transaction_add_reservation.await_args.args[0]


@pytest.fixture
def staff(monkeypatch):
    """The controller with slot 1, open next week with 10 free seats and no bookings; a new account gets id 10"""
    slot = SimpleNamespace(id=1, status=SlotStatus.OPEN, date=date.today() + timedelta(days=7),
                           start_time=time(12, 0), end_time=time(13, 0),
                           slot_tables=[SimpleNamespace(free_seats=10, is_available=True, table=None)])

    async def save(reservation, table_allocations):
        booking = SimpleNamespace(id=1, booking_reference="MH-TEST-001", slot=slot, requirements=[],
                                  status=ReservationStatus.CONFIRMED.value,
                                  **reservation.model_dump(exclude={"special_requirements"}))
        return booking, []

    controller = rc.ReservationController()
    controller.repo = MagicMock(get_time_slot=AsyncMock(return_value=slot),
                                get_reservation_confirmed=AsyncMock(return_value=None),
                                transaction_add_reservation=AsyncMock(side_effect=save))
    accounts = MagicMock(create_user=AsyncMock(return_value=SimpleNamespace(id=10)),
                         get_user=AsyncMock(), delete_user=AsyncMock())
    monkeypatch.setattr(rc, "UserController", lambda: accounts)
    monkeypatch.setattr(rc, "confirm_by_mail", MagicMock())
    monkeypatch.setattr(rc, "information_email", MagicMock())
    return controller, accounts


async def test_a_new_hiker_gets_an_account_with_a_random_password_sent_by_email(staff):
    controller, accounts = staff

    result = await controller.create_reservation_for_hiker(for_hiker(HikerType.NEW, **ALICE))

    account = accounts.create_user.await_args.args[0]
    assert (account.email, account.role, account.first_login) == ("alice@example.com", UserType.HIKER, True)
    assert result.user_id == 10
    # PO #46: the password goes to the hiker by email and is also shown to the employee
    rc.information_email.assert_called_once_with(rc.send_password_to_user_email, account, None)
    assert result.generated_password == account.password
    # without a contact email the confirmation goes to the email of the new account
    assert saved(controller).contact_email == "alice@example.com"
    rc.confirm_by_mail.assert_called_once()


async def test_an_existing_hiker_is_booked_with_the_email_of_the_account(staff):
    controller, accounts = staff
    accounts.get_user.return_value = ANNA

    result = await controller.create_reservation_for_hiker(for_hiker(HikerType.PRESENT, id=7))

    accounts.get_user.assert_awaited_once_with(7)
    assert (result.user_id, result.generated_password) == (7, None)
    assert saved(controller).contact_email == "anna@example.com"
    accounts.create_user.assert_not_awaited()
    rc.information_email.assert_not_called()


@pytest.mark.parametrize("found", [None, SimpleNamespace(id=7, role=UserType.EMPLOYEE, email="employee@example.com")])
async def test_an_existing_hiker_must_be_the_account_of_a_hiker(staff, found):
    controller, accounts = staff
    accounts.get_user.return_value = found

    with pytest.raises(NotFoundError, match="hiker not found"):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.PRESENT, id=7))
    controller.repo.transaction_add_reservation.assert_not_awaited()


async def test_a_hiker_already_booked_in_the_slot_is_refused(staff):
    controller, accounts = staff
    accounts.get_user.return_value = ANNA
    controller.repo.get_reservation_confirmed.return_value = SimpleNamespace(id=3)

    with pytest.raises(ConflictError, match="already has a confirmed booking"):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.PRESENT, id=7))
    controller.repo.get_reservation_confirmed.assert_awaited_once_with(7, 1)
    controller.repo.transaction_add_reservation.assert_not_awaited()


async def test_a_temporary_hiker_is_booked_without_an_account(staff):
    controller, accounts = staff

    result = await controller.create_reservation_for_hiker(for_hiker(HikerType.TEMPORARY))

    assert (result.user_id, result.generated_password, result.contact_email) == (None, None, None)
    accounts.create_user.assert_not_awaited()
    accounts.get_user.assert_not_awaited()
    # without an account there is no hiker to find in the other bookings of the slot
    controller.repo.get_reservation_confirmed.assert_not_awaited()


async def test_the_staff_does_not_follow_the_two_hours_of_the_hikers(staff, monkeypatch):
    controller, _ = staff
    two_hours = MagicMock()
    monkeypatch.setattr(rc, "validate_two_hour_rule", two_hours)

    await controller.create_reservation_for_hiker(for_hiker(HikerType.TEMPORARY))

    two_hours.assert_not_called()


@pytest.mark.parametrize("slot, error, message", [
    (None, NotFoundError, "time slot not found"),
    (SimpleNamespace(status=SlotStatus.CLOSED), ConflictError, "time slot is not open"),
])
async def test_a_missing_or_closed_slot_is_refused(staff, slot, error, message):
    controller, _ = staff
    controller.repo.get_time_slot.return_value = slot

    with pytest.raises(error, match=message):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.TEMPORARY))
    controller.repo.transaction_add_reservation.assert_not_awaited()


async def test_a_slot_already_started_is_refused(staff, monkeypatch):
    controller, _ = staff
    monkeypatch.setattr(rc, "check_time_employee_reservation", lambda slot: False)

    with pytest.raises(ConflictError, match="the time slot has already started"):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.TEMPORARY))
    controller.repo.transaction_add_reservation.assert_not_awaited()


async def test_a_party_larger_than_the_free_seats_is_refused(staff):
    controller, _ = staff

    with pytest.raises(ConflictError, match="Not enough seats available"):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.TEMPORARY, party_size=11))
    controller.repo.transaction_add_reservation.assert_not_awaited()


async def test_the_new_account_is_deleted_when_the_booking_fails(staff):
    controller, accounts = staff
    controller.repo.transaction_add_reservation.side_effect = RuntimeError("database error")

    with pytest.raises(RuntimeError, match="database error"):
        await controller.create_reservation_for_hiker(for_hiker(HikerType.NEW, **ALICE))
    accounts.delete_user.assert_awaited_once_with(10)
    rc.information_email.assert_not_called()


def test_the_random_password_can_be_read_to_the_hiker():
    # PO #46: 12 letters and digits, without look-alikes such as O and 0 or l and 1
    passwords = {rc.generate_password() for _ in range(100)}

    assert len(passwords) == 100
    for password in passwords:
        assert len(password) == 12 and password.isalnum() and not set(password) & set("IOl01")
