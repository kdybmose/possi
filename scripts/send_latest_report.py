#!/usr/bin/env python3
"""Deliver the latest generated report at 09:00.

Current delivery channels:
1) Console output (always)
2) Optional Slack webhook via env var: SLACK_WEBHOOK_URL
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "last_run.json"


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

    response = requests.post(webhook, json={"text": text}, timeout=15)
    response.raise_for_status()
    return True


def main() -> None:
    report_path = load_latest_report_path()
    report_text = report_path.read_text(encoding="utf-8")

    # Always present locally (e.g., logs / terminal)
    print("=" * 80)
    print("MORGENRAPPORT KL. 09:00")
    print("=" * 80)
    print(report_text)
    print("\nKilde:", report_path)

    # Optional push delivery
    pushed = send_to_slack(report_text)
    if pushed:
        print("Rapport sendt til Slack webhook.")
    else:
        print("Ingen Slack webhook sat (SLACK_WEBHOOK_URL), så kun lokal præsentation.")


if __name__ == "__main__":
    main()
