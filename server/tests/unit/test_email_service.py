"""Sending of the emails, with a fake mail server.

The text and HTML of the booking confirmation are tested in test_booking_service.py
(test_confirmation_email_follows_the_product_owner and
test_confirmation_email_without_requirements_says_so). Those tests replace the
sending, so this file checks the sending itself and the texts of the other emails.
"""
from datetime import date, time

import pytest
from unittest.mock import MagicMock
import server.service.email_service as email_service
from server.config.config import FRONTEND_URL
from server.models.DTO.menu_dto import ReservationChangeMenuEmail, ReservationForAdvise
from server.models.DTO.reservation_dto import ReservationMailDTO
from server.models.DTO.user_dto import ChangePasswordEmail, UserCreateDTO
from server.service.email_service import (send_booking_confirmation_email, send_change_menu_email,
                                          send_password_to_user_email, send_reset_password_to_user_email)


@pytest.fixture
def reservation():
    """Create a sample reservation for email tests."""

    return ReservationMailDTO(
        booking_reference="MH-20261104-ABC123",
        contact_email="hiker@test.com",
        date_str="2030-11-15",
        time_slot="12:00 - 13:00",
        hiker_name="Alice Walker",
        party_size=4,
        special_reqs=[{"description": "Vegetarian meal"}],
        booking_name="Alice Walker"
    )


def test_send_booking_confirmation_email_generates_payload(
    reservation, mock_smtp
):
    result = send_booking_confirmation_email(reservation)

    assert result["status"] == "SENT"
    assert result["to"] == "hiker@test.com"

    assert result["subject"] == (
        "Mountain Hut Booking Confirmation [MH-20261104-ABC123]"
    )

    assert "Alice Walker" in result["text_content"]
    assert "MH-20261104-ABC123" in result["html_content"]

    mock_smtp.send_message.assert_called_once()


@pytest.fixture
def mock_smtp(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "localhost")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_EMAIL", "test@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test-password")

    mock_server = MagicMock()
    mock_context = MagicMock()
    mock_context.__enter__.return_value = mock_server

    smtp_mock = MagicMock(return_value=mock_context)
    monkeypatch.setattr(
        email_service.smtplib, "SMTP", smtp_mock
    )
    return mock_server


def test_the_mail_of_a_cancelled_booking_says_so(reservation, mock_smtp):
    # MH-08: the hiker reads that the hut no longer waits for them
    result = send_booking_confirmation_email(reservation.model_copy(update={"cancelled": True}))

    assert result["subject"] == "Mountain Hut Booking Cancelled [MH-20261104-ABC123]"
    for content in (result["text_content"], result["html_content"]):
        assert "has been cancelled" in content
        assert "book again" in content


def test_the_mail_of_a_new_account_gives_the_temporary_password(mock_smtp):
    # MH-07: the staff opened the account, the hiker logs in with this password and then chooses one
    hiker = UserCreateDTO(email="alice@example.com", password="Tmp-<pass>-26", role="Hiker",
                          firstName="Alice", lastName="Walker", phone="+393401112233")

    result = send_password_to_user_email(hiker)

    assert (result["to"], result["subject"]) == ("alice@example.com", "Your Mountain Hut account")
    assert "Tmp-<pass>-26" in result["text_content"]
    # the password is shown as text, not read as HTML
    assert "Tmp-&lt;pass&gt;-26" in result["html_content"]
    assert f"{FRONTEND_URL}/login" in result["text_content"] and f"{FRONTEND_URL}/login" in result["html_content"]


def test_the_recovery_mail_carries_the_link_to_a_new_password(mock_smtp):
    link = f"{FRONTEND_URL}/set-password?token=abc"

    result = send_reset_password_to_user_email(ChangePasswordEmail(email="alice@example.com", link=link))

    assert (result["to"], result["subject"]) == ("alice@example.com", "Reset your Mountain Hut password")
    assert link in result["text_content"] and link in result["html_content"]


def test_the_mail_of_a_menu_change_lists_every_booking_of_that_address(mock_smtp):
    bookings = [ReservationForAdvise(resId=1, bookingRef="MH-1", date=date(2026, 12, 28), startTime=time(12), endTime=time(13)),
                ReservationForAdvise(resId=2, bookingRef="MH-2", date=date(2026, 12, 29), startTime=time(19), endTime=time(20, 30))]

    result = send_change_menu_email(ReservationChangeMenuEmail(contactEmail="anna@example.com", info=bookings))

    assert (result["to"], result["subject"]) == ("anna@example.com", "Mountain Hut Menu Updated [MH-1, MH-2]")
    for content in (result["text_content"], result["html_content"]):
        for detail in ("meals you booked", "MH-1", "28/12/2026, 12:00-13:00", "MH-2", "29/12/2026, 19:00-20:30"):
            assert detail in content
        # the link opens the page of the meal times, where the new menu is
        assert f"{FRONTEND_URL}/meals" in content


def test_without_a_mail_server_the_mail_fails_and_nothing_breaks(reservation, monkeypatch):
    # the booking stands without the mail: the sender answers FAILED instead of raising (README, Run with Docker)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    assert send_booking_confirmation_email(reservation)["status"] == "FAILED"

    monkeypatch.setenv("SMTP_HOST", "localhost")
    monkeypatch.setenv("SMTP_EMAIL", "test@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test-password")
    monkeypatch.setattr(email_service.smtplib, "SMTP", MagicMock(side_effect=OSError("connection refused")))
    failed = send_booking_confirmation_email(reservation)
    assert (failed["status"], failed["error"]) == ("FAILED", "connection refused")
