"""Email Template & Formatting Service (MH-03: Receive Confirmation)."""
from html import escape
import time
from typing import Dict, Any
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
from fastapi import BackgroundTasks
from server.models.DTO.menu_dto import ReservationChangeMenuEmail, ReservationForAdvise
from server.models.DTO.reservation_dto import ReservationMailDTO
from pathlib import Path
from server.config.config import FRONTEND_URL
from html import escape
from server.models.DTO.user_dto import ChangePasswordEmail, UserCreateDTO

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH)

def information_email(email_type,content,background_tasks:BackgroundTasks|None):
    """Sends the mail that email_type builds from content, after the answer when FastAPI gives its background tasks:
    the answer does not wait for the mail server, which kept the whole backend busy for up to 20 seconds"""
    if background_tasks is not None:
        background_tasks.add_task(send_with_retry,email_type,content)
    else:
        send_with_retry(email_type,content)

def send_with_retry(email_type,content, waits=(5, 10)):
    """Sends the mail, trying again after 5 and then 10 seconds.
    It runs after the answer, so the booking or the account stands anyway and a failure is only written in the log."""
    for wait in (*waits, None):
        result = email_type(content)
        if result["status"] == "SENT" or wait is None:
            break
        time.sleep(wait)
    if result["status"] != "SENT":
        # the subject tells which mail without writing the address of the person in the log;
        # flush, otherwise the line waits in a buffer when the output goes to a file or to Docker
        print(f"email not sent, {result.get('subject')}: {result.get('error')}", flush=True)
        
# MH-97: the three mails are a white card with a walnut line on top, the name of the hut small in walnut, the text, the details
# in a light box and the links in the sentences, no buttons (chosen by Luca); the plain text has no name at the top and keeps it as signature
FOOTER = "Sent automatically, please don't reply to this email."
P = 'style="margin: 0 0 16px;"'
MUTED = 'style="margin: 0 0 16px; color: #6b6158; font-size: 14px;"'
LINK = 'style="color: #7a4b2a; font-weight: 600; text-decoration: underline;"'

def email_page(title: str, body: str) -> str:
    """The HTML page around the body of every mail"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
</head>
<body style="margin: 0; padding: 24px; background-color: #f7f4f0; color: #2b211a; font-family: 'Segoe UI', Helvetica, Arial, sans-serif; font-size: 15px; line-height: 1.6;">
  <div style="max-width: 560px; margin: 0 auto; padding: 24px; background-color: #ffffff; border: 1px solid #ddd3c7; border-top: 4px solid #7a4b2a; border-radius: 12px;">
    <p style="margin: 0 0 16px; color: #7a4b2a; font-size: 12px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase;">Mountain Hut</p>
    <h1 style="margin: 0 0 16px; font-size: 20px; line-height: 1.3;">{title}</h1>
    {body}
  </div>
  <p style="max-width: 560px; margin: 12px auto 0; color: #6b6158; font-size: 12px; text-align: center;">{FOOTER}</p>
</body>
</html>"""

def email_row(label: str, value: str) -> str:
    cell = "padding: 4px 16px 4px 0; vertical-align: top;"
    return f'<tr><td style="{cell} color: #6b6158;">{label}</td><td style="{cell} font-weight: 600;">{value}</td></tr>'

def booking_sentences(reservation: ReservationMailDTO) -> tuple[str, str, str]:
    """Title, first sentence and last line of the booking mail, the same in the text and in the HTML (MH-03, MH-06, MH-08)"""
    guests = f"{reservation.party_size} guest{'' if reservation.party_size == 1 else 's'}"
    table = f"{guests} on {reservation.date_str}, {reservation.time_slot}"
    if reservation.cancelled:
        # the hut no longer waits for the hiker, so the mail ends with the chance to book again
        return ("Your booking has been cancelled", f"Your booking for {table} has been cancelled.",
                "You are welcome to book again whenever you like.")
    if reservation.changed:
        return "Your booking has been changed", f"Your booking has been changed, the table is now for {table}.", "See you at the hut."
    return "Your table is reserved", f"Your table for {table} is reserved.", "See you at the hut."

def format_booking_email_text(reservation: ReservationMailDTO) -> str:
    """Plain text of the booking mail: who booked, when, how many and the requirements, no table numbers (MH-03, PO #24)"""
    _, intro, closing = booking_sentences(reservation)
    # PO issues #4 and #29: one line per requirement, the allergies marked
    special_reqs = "".join(
        f"\n- {'ALLERGY: ' if r.has_allergy else ''}{r.description}" for r in reservation.special_reqs
    ) or " None specified"
    return f"""Hello {reservation.hiker_name},

{intro}

Reference: {reservation.booking_reference}
Booked under: {reservation.booking_name}
Allergies and diets:{special_reqs}

{closing}
Mountain Hut

--
{FOOTER}"""

def format_new_user_email_text(user: UserCreateDTO) -> str:
    """Plain text of the mail with the temporary password of an account made by the staff (MH-07)"""
    return f"""Hello {user.firstName} {user.lastName},

The hut staff created a Mountain Hut account for you when they booked your table. Your temporary password is:

{user.password}

Log in with this email address and the password above, and choose your own password: {FRONTEND_URL}/login

Mountain Hut

--
{FOOTER}"""

def format_change_password_request_text(content: ChangePasswordEmail) -> str:
    """Plain text of the password recovery mail; the link lasts 24 hours (TOKEN_LIFESPAN_HOURS_FORGOT)"""
    return f"""Hello,

Someone asked to reset the password of the Mountain Hut account with this email address. To choose a new password, open this link:

{content.link}

The link works once and for 24 hours. If you did not ask for it, ignore this email and your password stays as it is.

Mountain Hut

--
{FOOTER}"""

def format_change_menu_text(info: list[ReservationForAdvise]) -> str:
    """Plain text of the email notifying customers about menu changes."""

    reservations = ""

    for reservation in info:
        # the page of the meal times shows the menu of every day
        menu_url = f"{FRONTEND_URL}/meals"

        date = reservation.date.strftime("%d/%m/%Y")
        start_time = reservation.startTime.strftime("%H:%M")
        end_time = reservation.endTime.strftime("%H:%M")

        reservations += f"""
            Booking reference: {reservation.bookingRef}
            Date: {date}
            Start time: {start_time}
            End time: {end_time}
            Menu: {menu_url}

            """

    return f"""Dear customer,

We would like to inform you that some menus associated with your reservations have changed.

Below you can find the affected reservations. Open the corresponding link to view the updated menu.

{reservations}
Thank you for your attention.

Mountain Hut

--
{FOOTER}"""

def format_booking_email_html(reservation: ReservationMailDTO) -> str:
    """HTML of the booking mail, with the same content as the plain text (MH-03)"""
    heading, intro, closing = booking_sentences(reservation)
    # name and requests are typed by the user: escaped, so they reach the mail as text and not as HTML or links
    special_reqs = "<br>".join(
        f'<strong style="color: #c2410c;">Allergy: {escape(r.description)}</strong>' if r.has_allergy else escape(r.description)
        for r in reservation.special_reqs
    ) or "None specified"
    body = f"""<p {P}>Hello {escape(reservation.hiker_name)},</p>
    <p {P}>{intro}</p>
    <div style="background-color: #f7f4f0; border-radius: 8px; padding: 12px 16px;">
    <table style="border-collapse: collapse; font-size: 15px;">
      {email_row("Reference", reservation.booking_reference)}
      {email_row("Booked under", escape(reservation.booking_name))}
      {email_row("Allergies and diets", special_reqs)}
    </table>
    </div>
    <p style="margin: 24px 0 0;">{closing}</p>"""
    return email_page(heading, body)

def format_new_user_email_html(user: UserCreateDTO) -> str:
    """HTML of the mail with the temporary password of an account made by the staff (MH-07)"""
    body = f"""<p {P}>Hello {escape(str(user.firstName))} {escape(str(user.lastName))},</p>
    <p {P}>The hut staff created a Mountain Hut account for you when they booked your table. Your temporary password is:</p>
    <div style="margin: 0 0 16px; background-color: #f7f4f0; border-radius: 8px; padding: 12px 16px; font-family: Consolas, Menlo, monospace; font-size: 20px; font-weight: 700; word-break: break-all;">{escape(user.password)}</div>
    <p {P}><a href="{FRONTEND_URL}/login" {LINK}>Log in to Mountain Hut</a> with this email address and the password above, and choose your own password.</p>"""
    return email_page("Your account is ready", body)

def format_change_password_request_html(content: ChangePasswordEmail) -> str:
    """HTML of the password recovery mail; the link lasts 24 hours (TOKEN_LIFESPAN_HOURS_FORGOT)"""
    link = escape(str(content.link))
    body = f"""<p {P}>Hello,</p>
    <p {P}>Someone asked to reset the password of the Mountain Hut account with this email address. <a href="{link}" {LINK}>Choose a new password</a>.</p>
    <p {MUTED}>The link works once and for 24 hours. If you did not ask for it, ignore this email and your password stays as it is.</p>"""
    return email_page("Reset your password", body)


def format_change_menu_html(info: list[ReservationForAdvise]) -> str:
    """HTML email notifying the customer about menu changes."""

    heading = "Change menu in your reservation(s)"
    rows = ""

    for reservation in info:
        # the page of the meal times shows the menu of every day
        menu_url = f"{FRONTEND_URL}/meals"

        date = reservation.date.strftime("%d/%m/%Y")
        start_time = reservation.startTime.strftime("%H:%M")
        end_time = reservation.endTime.strftime("%H:%M")

        rows += f"""
        <tr>
            <td style="padding: 0;">
                <a href="{escape(menu_url, quote=True)}"
                style="display: block; padding: 10px; text-decoration: none; color: #2563eb;">
                    {escape(reservation.bookingRef)}
                </a>
            </td>
            <td style="padding: 0;">
                <a href="{escape(menu_url, quote=True)}"
                style="display: block; padding: 10px; text-decoration: none; color: #2563eb;">
                    {date}
                </a>
            </td>
            <td style="padding: 0;">
                <a href="{escape(menu_url, quote=True)}"
                style="display: block; padding: 10px; text-decoration: none; color: #2563eb;">
                    {start_time}
                </a>
            </td>
            <td style="padding: 0;">
                <a href="{escape(menu_url, quote=True)}"
                style="display: block; padding: 10px; text-decoration: none; color: #2563eb;">
                    {end_time}
                </a>
            </td>
        </tr>
        """

    body = f"""
    <p {P}>Dear customer,</p>

    <p {P}>
        We would like to inform you that some menus associated
        with your reservations have changed.
        Below you can find the affected reservations.
        Click on a row to view the updated menu.
    </p>

    <div style="background-color: #f7f4f0; border-radius: 8px; padding: 12px 16px;">
        <table style="border-collapse: collapse; width: 100%; font-size: 15px;">
            <thead>
                <tr>
                    <th style="text-align: left; padding: 10px;">
                        Booking reference
                    </th>
                    <th style="text-align: left; padding: 10px;">
                        Date
                    </th>
                    <th style="text-align: left; padding: 10px;">
                        Start time
                    </th>
                    <th style="text-align: left; padding: 10px;">
                        End time
                    </th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
    </div>

    <p style="margin: 24px 0 0;">
        Thank you for your attention.
    </p>
    """

    return email_page(heading, body)

def email_subject(reservation: ReservationMailDTO) -> str:
  if reservation.cancelled:
    label = "Cancelled"
  elif reservation.changed:
    label = "Updated"
  else:
    label = "Confirmation"
  return f"Mountain Hut Booking {label} [{reservation.booking_reference}]"

def send_booking_confirmation_email(reservation: ReservationMailDTO) -> Dict[str, Any]:
  subject = email_subject(reservation)
  to_email = reservation.contact_email
  text_content = format_booking_email_text(reservation)
  html_content = format_booking_email_html(reservation)
  return sender_email(subject,to_email,text_content,html_content)

def send_password_to_user_email(user:UserCreateDTO):
  subject="Your Mountain Hut account"
  to_email=user.email
  text_content= format_new_user_email_text(user)
  html_content= format_new_user_email_html(user)
  return sender_email(subject,to_email,text_content,html_content)

def send_reset_password_to_user_email(content:ChangePasswordEmail):
  subject="Reset your Mountain Hut password"
  to_email=content.email
  text_content= format_change_password_request_text(content)
  html_content= format_change_password_request_html(content)
  return sender_email(subject,to_email,text_content,html_content)

def send_change_menu_email(content:ReservationChangeMenuEmail):
  subject="Change menu in your reservation(s)"
  to_email=content.contactEmail
  text_content= format_change_menu_text(content.info)
  html_content= format_change_menu_html(content.info)
  return sender_email(subject,to_email,text_content,html_content)

def sender_email(subject:str,to_email:str,text_content:str,html_content:str) -> Dict[str, Any]:
  """
  Format and dispatch the booking confirmation email to the hiker (MH-03).
  Returns delivery metadata including recipient, subject, text, and html body.
  """
  message=EmailMessage()
  message["Subject"]=subject
  message["From"]=os.getenv("SMTP_EMAIL")
  message["To"] = to_email

  message.set_content(text_content)
  message.add_alternative(html_content, subtype="html")
  try:
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", 587))
    email = os.getenv("SMTP_EMAIL")
    password = os.getenv("SMTP_PASSWORD")

    if not all([host, email, password]):
        raise ValueError("Missing SMTP configuration in .env")

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()

        server.login(email, password)
        server.send_message(message)

    return {
        "status": "SENT",
        "to": to_email,
        "subject": subject,
        "text_content": text_content,
        "html_content": html_content,
    }
  except Exception as e:
        return {
            "status": "FAILED",
            "to": to_email,
            "subject": subject,
            "error": str(e)
        }  

