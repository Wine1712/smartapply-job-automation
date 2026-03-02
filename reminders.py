from __future__ import annotations
from datetime import date, datetime
from typing import List, Dict

# Optional email (still FREE). Only use if you want:
# - You must create a Gmail "App Password" (recommended) or use another SMTP provider.
import os
import smtplib
from email.message import EmailMessage


def due_followups(apps: List[Dict], today: date | None = None) -> List[Dict]:
    if today is None:
        today = date.today()

    due = []
    for a in apps:
        try:
            d = datetime.fromisoformat(a["followup_date"]).date()
        except Exception:
            continue
        if d <= today and a["status"] not in {"Rejected", "Offer", "Closed"}:
            due.append(a)

    return due


def send_email_reminder(to_email: str, subject: str, body: str) -> None:
    """
    Free SMTP email sending.
    Set env vars before running:
      export SMARTAPPLY_SMTP_USER="yourgmail@gmail.com"
      export SMARTAPPLY_SMTP_PASS="your_app_password"
      export SMARTAPPLY_SMTP_HOST="smtp.gmail.com"
      export SMARTAPPLY_SMTP_PORT="587"
    """
    user = os.getenv("SMARTAPPLY_SMTP_USER")
    pw = os.getenv("SMARTAPPLY_SMTP_PASS")
    host = os.getenv("SMARTAPPLY_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMARTAPPLY_SMTP_PORT", "587"))

    if not user or not pw:
        raise RuntimeError("Missing SMTP credentials. Set SMARTAPPLY_SMTP_USER and SMARTAPPLY_SMTP_PASS.")

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(host, port) as server:
        server.starttls()
        server.login(user, pw)
        server.send_message(msg)