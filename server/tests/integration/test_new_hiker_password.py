"""Integration tests of the new hiker and the passwords (MH-117, story MH-07): the account that the staff opens with
POST /api/reservations/for-hiker and its random password (PO #46), the password change forced at the first login
(PO #36) and the recovery of a forgotten password by email, with a link valid 24 hours."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from server.config.config import ALGORITHM, SECRET_KEY
from server.models.DAO.reservation import ReservationDAO
from server.models.DAO.user import UserDAO
from server.service.auth_service import SET_PASSWORD
from server.utils.security import verify_password
from test_auth import ANNA
from test_booking import add_hiker, add_slot
from test_slots import login_as

ALICE = {"email": "alice@example.com", "firstName": "Alice", "lastName": "Walker", "phone": "+393401112233"}
NEW_PASSWORD = "Edelweiss-2026"


def book_for_a_new_hiker(client, db, slot, hiker=ALICE):
    return client.post("/api/reservations/for-hiker", json={
        "slot_id": slot,
        "party_size": 2,
        "hiker_type": "New",
        "contact_name": "Alice Walker",
        "user_info": hiker,
    }, headers=login_as(db, "Employee"))


def login(client, email, password):
    return client.post("/api/auth/login", json={"username": email, "password": password})


def set_password(client, token, email):
    return client.post("/api/auth/recovery-password/setPassword", json={"email": email, "password": NEW_PASSWORD},
                       headers={"Authorization": f"Bearer {token}"})


def ask_recovery(client, monkeypatch, email):
    """The answer to a forgotten password and the emails it sent"""
    sent = []
    monkeypatch.setattr("server.controllers.user_controller.send_reset_password_to_user_email",
                        lambda mail: sent.append(mail) or {"status": "SENT"})
    return client.post("/api/auth/recovery-password", json={"email": email}), sent


def token_in(mail):
    """The token of the link in the email, the one that the set-password page sends back"""
    return str(mail.link).split("?token=")[1]


def test_a_new_hiker_gets_an_account_with_a_random_password_sent_by_email(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr("server.controllers.reservation_controller.send_password_to_user_email",
                        lambda account: sent.append(account) or {"status": "SENT"})

    response = book_for_a_new_hiker(client, db, add_slot(db, [6]))

    assert response.status_code == 201
    booking = response.json()
    password = booking["generated_password"]
    hiker = db.get(UserDAO, booking["user_id"])
    assert (hiker.email, hiker.first_name, hiker.last_name, hiker.role) == ("alice@example.com", "Alice", "Walker", "Hiker")
    # only its hash is saved, and the hiker has to change it at the first login
    assert hiker.password_hash != password and verify_password(password, hiker.password_hash)
    assert hiker.first_login
    assert [(account.email, account.password) for account in sent] == [("alice@example.com", password)]
    assert db.get(ReservationDAO, booking["id"]).user_id == hiker.id


@pytest.mark.parametrize("missing", ["email", "firstName", "lastName", "phone"])
def test_a_new_hiker_gives_what_a_registration_asks(client, db, missing):
    # PO #22: without one of these details nothing is saved, neither the account nor the booking
    response = book_for_a_new_hiker(client, db, add_slot(db, [6]), {**ALICE, missing: None})

    assert response.status_code == 422
    assert db.query(UserDAO).filter_by(role="Hiker").count() == 0
    assert db.query(ReservationDAO).count() == 0


def test_the_new_account_is_deleted_when_the_booking_is_refused(client, db):
    response = book_for_a_new_hiker(client, db, add_slot(db, [6], status="CLOSED"))

    assert response.status_code == 409
    assert db.query(UserDAO).filter_by(email=ALICE["email"]).count() == 0
    assert db.query(ReservationDAO).count() == 0


def test_a_new_hiker_with_the_email_of_an_account_is_refused_and_the_account_stays(client, db):
    add_hiker(db, ALICE["email"])

    response = book_for_a_new_hiker(client, db, add_slot(db, [6]))

    assert response.status_code == 409
    assert db.query(UserDAO).filter_by(email=ALICE["email"]).count() == 1
    assert db.query(ReservationDAO).count() == 0


def test_the_random_password_opens_only_the_password_change_until_the_hiker_changes_it(client, db):
    password = book_for_a_new_hiker(client, db, add_slot(db, [6])).json()["generated_password"]

    first = login(client, ALICE["email"], password).json()

    assert first["mustChangePassword"] is True
    # PO #36: this token does not open the pages of a hiker, only the change of the password
    token = first["token"]
    assert client.get("/api/reservations/user", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert set_password(client, token, ALICE["email"]).status_code == 200
    assert login(client, ALICE["email"], password).status_code == 401
    after = login(client, ALICE["email"], NEW_PASSWORD)
    assert after.status_code == 200
    assert after.json()["mustChangePassword"] is False
    # it changes the password only once
    assert set_password(client, token, ALICE["email"]).status_code == 403


def test_the_password_changes_only_with_a_valid_token_of_that_email(client, db):
    password = book_for_a_new_hiker(client, db, add_slot(db, [6])).json()["generated_password"]
    token = login(client, ALICE["email"], password).json()["token"]
    client.post("/api/auth/register", json=ANNA)
    expired = jwt.encode({"sub": ALICE["email"], "purpose": SET_PASSWORD,
                          "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, SECRET_KEY, algorithm=ALGORITHM)

    nobody = jwt.encode({"sub": "nobody@example.com", "purpose": SET_PASSWORD,
                         "exp": datetime.now(timezone.utc) + timedelta(minutes=10)}, SECRET_KEY, algorithm=ALGORITHM)

    # the token of Alice for the account of Anna or for an email without account, an expired token, a token of an
    # email without account, a text that is not a token, no token at all, the token of a normal login
    assert set_password(client, token, ANNA["email"]).status_code == 401
    assert set_password(client, token, "nobody@example.com").status_code == 401
    assert set_password(client, expired, ALICE["email"]).status_code == 401
    assert set_password(client, nobody, "nobody@example.com").status_code == 401
    assert set_password(client, "not-a-token", ALICE["email"]).status_code == 401
    assert client.post("/api/auth/recovery-password/setPassword",
                       json={"email": ALICE["email"], "password": NEW_PASSWORD}).status_code == 401
    normal = login(client, ANNA["email"], ANNA["password"]).json()["token"]
    assert set_password(client, normal, ANNA["email"]).status_code == 401
    assert login(client, ALICE["email"], password).status_code == 200
    assert login(client, ANNA["email"], ANNA["password"]).status_code == 200


def test_a_forgotten_password_is_changed_with_the_link_of_the_email_valid_24_hours(client, monkeypatch):
    client.post("/api/auth/register", json=ANNA)

    response, sent = ask_recovery(client, monkeypatch, ANNA["email"])

    assert response.status_code == 200
    [mail] = sent
    assert mail.email == ANNA["email"]
    assert str(mail.link).split("?")[0].endswith("/set-password")
    expires = datetime.fromtimestamp(jwt.decode(token_in(mail), SECRET_KEY, algorithms=[ALGORITHM])["exp"], timezone.utc)
    assert timedelta(hours=23, minutes=59) < expires - datetime.now(timezone.utc) <= timedelta(hours=24)
    assert set_password(client, token_in(mail), ANNA["email"]).status_code == 200
    assert login(client, ANNA["email"], ANNA["password"]).status_code == 401
    assert login(client, ANNA["email"], NEW_PASSWORD).status_code == 200


def test_the_recovery_answers_the_same_for_an_email_without_account_and_sends_nothing(client, monkeypatch):
    client.post("/api/auth/register", json=ANNA)
    known, _ = ask_recovery(client, monkeypatch, ANNA["email"])

    unknown, sent = ask_recovery(client, monkeypatch, "nobody@example.com")

    assert (unknown.status_code, unknown.json()) == (200, known.json())
    assert sent == []


def test_a_login_with_the_old_password_cancels_the_recovery_asked_by_someone_else(client, monkeypatch):
    client.post("/api/auth/register", json=ANNA)
    _, [mail] = ask_recovery(client, monkeypatch, ANNA["email"])

    assert login(client, ANNA["email"], ANNA["password"]).json()["mustChangePassword"] is False
    assert set_password(client, token_in(mail), ANNA["email"]).status_code == 403
