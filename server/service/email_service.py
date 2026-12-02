"""Email Template & Formatting Service (MH-03: Receive Confirmation)."""
from html import escape
import time
from typing import Dict, Any
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
from fastapi import BackgroundTasks
from server.models.DTO.reservation_dto import ReservationMailDTO
from pathlib import Path
from server.config.config import FRONTEND_URL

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
        
def format_booking_email_text(reservation: ReservationMailDTO) -> str:
    """
    Generate plain text confirmation email for a reservation (MH-03).
    Includes:
    - booking reference
    - date and time slot
    - party size
    - possible party requirements (allergies)
    - name of the hiker who made the reservation
    """
    hiker_name=reservation.hiker_name
    ref= reservation.booking_reference
    date_str = reservation.date_str
    time_slot = reservation.time_slot
    party_size = reservation.party_size
    booking_name=reservation.booking_name
    # PO issues #4 and #29: one line per requirement, the allergies marked
    special_reqs = "".join(
        f"\n  - {'ALLERGY: ' if r.has_allergy else ''}{r.description}" for r in reservation.special_reqs
    ) or "    None specified"
    # after a cancellation the hut no longer waits for the hiker, so the mail ends with the chance to book again
    text_closing = "We look forward to welcoming you to the hut!"
    if reservation.cancelled:
        text_title = "RESERVATION CANCELLED"
        text_intro = "Your reservation has been cancelled. Here are the details of the cancelled booking."
        text_closing = "You are welcome to book again whenever you like."
    elif reservation.changed:
        text_title = "RESERVATION UPDATED"
        text_intro = "Your booking has been changed. Here are the new details."
    else:
        text_title = "RESERVATION CONFIRMATION"
        text_intro = "Thank you for booking with Mountain Hut! Your reservation is confirmed."
    text = f"""============================================================
           MOUNTAIN HUT - {text_title}
============================================================

Dear {hiker_name},

{text_intro}

------------------------------------------------------------
BOOKING DETAILS (Reference: {ref})
------------------------------------------------------------
* Booking Name:        {booking_name}
* Booking Reference:   {ref}
* Date:                {date_str}
* Time Slot:           {time_slot}
* Party Size:          {party_size} person(s)
* Special Requests:{special_reqs}

{text_closing}

Warm regards,
The Mountain Hut Team
============================================================
"""
    return text.strip()

def format_new_user_email_text(user: UserCreateDTO) -> str:
    """
    Generate plain text email for a newly created hiker account.
    Includes the user's name, temporary password and login link.
    """

    first_name = str(user.firstName)
    last_name = str(user.lastName)
    password = user.password

    login_url = f"{FRONTEND_URL}/login"

    text = f"""============================================================
           MOUNTAIN HUT - ACCOUNT CREATED
============================================================

Dear {first_name} {last_name},

A Mountain Hut account has been created for you.
You can use the credentials below to log in for the first time.

------------------------------------------------------------
ACCOUNT CREDENTIALS
------------------------------------------------------------
* Username: {user.email}
* Temporary Password: {password}

IMPORTANT:
You will be required to change your password the first time
you log in.

------------------------------------------------------------
LOGIN
------------------------------------------------------------
Access Mountain Hut using the following link:

{login_url}

Welcome to Mountain Hut!

Warm regards,
The Mountain Hut Team
============================================================
"""
    return text.strip()

def format_change_password_request_text(content: ChangePasswordEmail) -> str:
    """
    Generate plain text email for password recovery.
    The reset link expires after 24 hours.
    """

    link = str(content.link)

    text = f"""============================================================
           MOUNTAIN HUT - PASSWORD RESET REQUEST
============================================================

Hello,

We received a request to reset the password associated
with your Mountain Hut account.

If you made this request, use the link below to choose
a new password:

{link}

------------------------------------------------------------
IMPORTANT INFORMATION
------------------------------------------------------------

* This link will expire in 24 hours.
* The link can only be used once.

If you did not request a password reset, you can safely
ignore and delete this email.

Your password will remain unchanged.

------------------------------------------------------------

Best regards,
The Mountain Hut Team

============================================================
"""
    return text.strip()

def format_booking_email_html(reservation: ReservationMailDTO) -> str:
    """
    Generate a clean, responsive HTML email template for booking confirmation (MH-03).
    """
    # name and requests are typed by the user: escaped, so they reach the mail as text and not as HTML or links
    hiker_name=escape(reservation.hiker_name)
    ref= reservation.booking_reference
    date_str = reservation.date_str
    time_slot = reservation.time_slot
    party_size = reservation.party_size
    # typed in the booking form, so as text like the name above, not as HTML
    booking_name=escape(reservation.booking_name)
    special_reqs = "<br>".join(
        f'<strong style="color: #c2410c;">Allergy: {escape(r.description)}</strong>' if r.has_allergy else escape(r.description)
        for r in reservation.special_reqs
    ) or "None specified"
    html_closing = "We look forward to seeing you at the hut!"
    if reservation.cancelled:
        html_title = "Reservation Cancelled"
        html_intro = "Your table reservation has been cancelled. Here are the details of the cancelled booking:"
        html_closing = "You are welcome to book again whenever you like."
    elif reservation.changed:
        html_title = "Reservation Updated"
        html_intro = "Your booking has been changed. Here are the new details:"
    else:
        html_title = "Reservation Confirmation"
        html_intro = "Your table reservation is confirmed. Here are the details of your booking:"
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Mountain Hut {html_title}</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">
  <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    
    <!-- Header -->
    <div style="background-color: #0f172a; color: #ffffff; padding: 28px 24px; text-align: center;">
      <h1 style="margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.5px;">Mountain Hut</h1>
      <p style="margin: 6px 0 0; color: #94a3b8; font-size: 14px;">{html_title}</p>
    </div>

    <!-- Body -->
    <div style="padding: 24px;">
      <p style="margin-top: 0; font-size: 16px;">Dear <strong>{hiker_name}</strong>,</p>
      <p style="color: #475569; font-size: 15px; line-height: 1.5;">{html_intro}</p>

      <!-- Reference Badge -->
      <div style="background-color: #f1f5f9; border-left: 4px solid #3b82f6; padding: 14px 18px; margin: 20px 0; border-radius: 0 8px 8px 0;">
        <span style="font-size: 12px; text-transform: uppercase; color: #64748b; font-weight: 600;">Booking Reference</span>
        <div style="font-size: 20px; font-weight: 800; color: #0f172a; letter-spacing: 0.5px;">{ref}</div>
      </div>

      <!-- Details Table -->
      <table style="width: 100%; border-collapse: collapse; margin-bottom: 24px; font-size: 14px;">
        <tr>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; color: #64748b; width: 40%;">Booking Name</td>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{booking_name}</td>
        </tr>
        <tr>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; color: #64748b;">Date</td>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{date_str}</td>
        </tr>
        <tr>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; color: #64748b;">Time Slot</td>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{time_slot}</td>
        </tr>
        <tr>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; color: #64748b;">Party Size</td>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{party_size} person(s)</td>
        </tr>
        <tr>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; color: #64748b;">Special Requirements</td>
          <td style="padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-weight: 500; color: #334155;">{special_reqs}</td>
        </tr>
      </table>

      <p style="margin-bottom: 0; font-size: 14px; color: #475569;">
        {html_closing}<br>
        <strong>The Mountain Hut Team</strong>
      </p>
    </div>

    <!-- Footer -->
    <div style="background-color: #f8fafc; border-top: 1px solid #e2e8f0; padding: 16px 24px; text-align: center; font-size: 12px; color: #94a3b8;">
      Mountain Hut Hospitality & Refuge System &bull; Automatic notification &bull; Please do not reply directly to this email
    </div>
  </div>
</body>
</html>"""
    return html

def format_new_user_email_html(user: UserCreateDTO) -> str:
    """
    Generate an HTML email for a newly created hiker account.
    The user must change the password at the first login.
    """

    first_name = escape(str(user.firstName))
    last_name = escape(str(user.lastName))
    password = escape(user.password)

    login_url = f"{FRONTEND_URL}/login"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Mountain Hut - Account Created</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">

  <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">

    <!-- Header -->
    <div style="background-color: #0f172a; color: #ffffff; padding: 28px 24px; text-align: center;">
      <h1 style="margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.5px;">Mountain Hut</h1>
      <p style="margin: 6px 0 0; color: #94a3b8; font-size: 14px;">Your account has been created</p>
    </div>

    <!-- Body -->
    <div style="padding: 24px;">
      <p style="margin-top: 0; font-size: 16px;">
        Dear <strong>{first_name} {last_name}</strong>,
      </p>

      <p style="color: #475569; font-size: 15px; line-height: 1.5;">
        A Mountain Hut account has been created for you. You can use the credentials below to log in for the first time.
      </p>

      <!-- Credentials -->
      <div style="background-color: #f1f5f9; border-left: 4px solid #3b82f6; padding: 14px 18px; margin: 20px 0; border-radius: 0 8px 8px 0;">
        <span style="font-size: 12px; text-transform: uppercase; color: #64748b; font-weight: 600;">Temporary Password</span>
        <div style="font-size: 20px; font-weight: 800; color: #0f172a; letter-spacing: 0.5px; word-break: break-word;">
          {password}
        </div>
      </div>

      <!-- First Login Warning -->
      <div style="background-color: #fff7ed; border-left: 4px solid #f97316; padding: 14px 18px; margin: 20px 0; border-radius: 0 8px 8px 0;">
        <p style="margin: 0; font-size: 14px; color: #9a3412; line-height: 1.5;">
          <strong>Important:</strong> You will be required to change this password the first time you log in.
        </p>
      </div>

      <!-- Login Button -->
      <div style="text-align: center; margin: 28px 0;">
        <a href="{login_url}"
           style="display: inline-block; background-color: #2563eb; color: #ffffff; text-decoration: none; padding: 12px 28px; border-radius: 8px; font-size: 15px; font-weight: 600;">
          Log In to Mountain Hut
        </a>
      </div>

      <p style="margin-bottom: 0; font-size: 14px; color: #475569;">
        Welcome to Mountain Hut!<br>
        <strong>The Mountain Hut Team</strong>
      </p>
    </div>

    <!-- Footer -->
    <div style="background-color: #f8fafc; border-top: 1px solid #e2e8f0; padding: 16px 24px; text-align: center; font-size: 12px; color: #94a3b8;">
      Mountain Hut Hospitality & Refuge System &bull; Automatic notification &bull; Please do not reply directly to this email
    </div>

  </div>
</body>
</html>"""

    return html

def format_change_password_request_html(content: ChangePasswordEmail) -> str:
    """
    Generate an HTML email for password recovery.
    The reset link expires after 24 hours.
    """

    link = escape(str(content.link))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Mountain Hut - Password Reset</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">

  <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">

    <!-- Header -->
    <div style="background-color: #0f172a; color: #ffffff; padding: 28px 24px; text-align: center;">
      <h1 style="margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.5px;">Mountain Hut</h1>
      <p style="margin: 6px 0 0; color: #94a3b8; font-size: 14px;">Password Reset Request</p>
    </div>

    <!-- Body -->
    <div style="padding: 24px;">

      <p style="margin-top: 0; font-size: 16px;">
        Hello,
      </p>

      <p style="color: #475569; font-size: 15px; line-height: 1.5;">
        We received a request to reset the password associated with your Mountain Hut account.
        If you made this request, click the button below to choose a new password.
      </p>

      <!-- Reset Button -->
      <div style="text-align: center; margin: 28px 0;">
        <a href="{link}"
           style="display: inline-block; background-color: #2563eb; color: #ffffff; text-decoration: none; padding: 12px 28px; border-radius: 8px; font-size: 15px; font-weight: 600;">
          Reset Password
        </a>
      </div>

      <p style="color: #475569; font-size: 14px; line-height: 1.5;">
        This link will expire in <strong>24 hours</strong>.
        For security reasons, it can only be used once.
      </p>

      <!-- Security Warning -->
      <div style="background-color: #fff7ed; border-left: 4px solid #f97316; padding: 14px 18px; margin: 20px 0; border-radius: 0 8px 8px 0;">
        <p style="margin: 0; font-size: 14px; color: #9a3412; line-height: 1.5;">
          <strong>Didn't request a password reset?</strong><br>
          If you did not make this request, you can safely ignore and delete this email.
          Your password will remain unchanged.
        </p>
      </div>

      <p style="color: #475569; font-size: 14px; line-height: 1.5;">
        If the button doesn't work, you can also copy and paste the following link into your browser:
        <br>
        <a href="{link}" style="color: #2563eb; word-break: break-all;">{link}</a>
      </p>

      <p style="margin-bottom: 0; font-size: 14px; color: #475569;">
        Best regards,<br>
        <strong>The Mountain Hut Team</strong>
      </p>

    </div>

    <!-- Footer -->
    <div style="background-color: #f8fafc; border-top: 1px solid #e2e8f0; padding: 16px 24px; text-align: center; font-size: 12px; color: #94a3b8;">
      Mountain Hut Hospitality & Refuge System &bull; Automatic notification &bull; Please do not reply directly to this email
    </div>

  </div>
</body>
</html>"""

    return html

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
  subject="First login in Mountain Hut"
  to_email=user.email
  text_content= format_new_user_email_text(user)
  html_content= format_new_user_email_html(user)
  return sender_email(subject,to_email,text_content,html_content)

def send_reset_password_to_user_email(content:ChangePasswordEmail):
  subject="Reset password in Mountain Hut"
  to_email=content.email
  text_content= format_change_password_request_text(content)
  html_content= format_change_password_request_html(content)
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

