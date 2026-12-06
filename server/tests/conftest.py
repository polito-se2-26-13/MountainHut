import pytest


@pytest.fixture(autouse=True)
def no_real_mail(monkeypatch):
    """With a server/.env every booking, new account and password recovery of the tests would really send a mail."""
    for mail in ("reservation_controller.send_booking_confirmation_email",
                 "reservation_controller.send_password_to_user_email",
                 "user_controller.send_reset_password_to_user_email"):
        monkeypatch.setattr(f"server.controllers.{mail}", lambda content: {"status": "SENT"})
