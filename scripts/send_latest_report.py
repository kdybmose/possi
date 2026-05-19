#!/usr/bin/env python3
"""Deliver the latest generated report at 09:00.

Current delivery channels:
1) Console output (always)
2) Optional Slack webhook via env var: SLACK_WEBHOOK_URL
3) Optional e-mail via SMTP env vars
"""

from __future__ import annotations

import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from urllib import request

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "last_run.json"
DEFAULT_EMAIL_TO = "dybmose@hotmail.com"


def load_latest_report_path() -> Path:
    if not DATA_FILE.exists():
        raise FileNotFoundError("Ingen kørsel fundet endnu. Kør investment_robot.py først.")

    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    report_path = Path(payload["report_path"])
    if not report_path.exists():
        raise FileNotFoundError(f"Rapportfilen findes ikke: {report_path}")
    return report_path


def send_to_slack(text: str) -> bool:
    webhook = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook:
        return False

    payload = json.dumps({"text": text}).encode("utf-8")
    req = request.Request(
        webhook,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=15) as response:
        if response.status >= 400:
            raise RuntimeError(f"Slack webhook failed with status: {response.status}")
    return True


def send_email(subject: str, body: str) -> bool:
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    email_from = os.getenv("EMAIL_FROM", smtp_user or "")
    email_to = os.getenv("EMAIL_TO", DEFAULT_EMAIL_TO)
    smtp_starttls = os.getenv("SMTP_STARTTLS", "true").lower() in {"1", "true", "yes"}

    required = [smtp_host, smtp_user, smtp_password, email_from, email_to]
    if any(not value for value in required):
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = email_from
    message["To"] = email_to
    message.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
        if smtp_starttls:
            server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(message)
    return True


def main() -> None:
    report_path = load_latest_report_path()
    report_text = report_path.read_text(encoding="utf-8")

    print("=" * 80)
    print("MORGENRAPPORT KL. 09:00")
    print("=" * 80)
    print(report_text)
    print("\nKilde:", report_path)

    slack_pushed = send_to_slack(report_text)
    if slack_pushed:
        print("Rapport sendt til Slack webhook.")
    else:
        print("Ingen Slack webhook sat (SLACK_WEBHOOK_URL).")

    subject = "Morgenrapport fra investeringsrobot"
    email_sent = send_email(subject=subject, body=report_text)
    if email_sent:
        print("Rapport sendt på e-mail.")
    else:
        print("E-mail ikke sendt: sæt SMTP_HOST, SMTP_USER, SMTP_PASSWORD og evt. EMAIL_TO.")


if __name__ == "__main__":
    main()
