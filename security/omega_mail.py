"""
OMEGA Mail Alerts
=================
Minimal SMTP alert sender for agentic-OS (README phase 18).

Configuration comes from the environment:

- SMTP_HOST and SMTP_PORT (default 587): the SMTP server.
- SMTP_USER and SMTP_PASSWORD: login credentials, when the server
  requires them.
- ALERT_FROM: the From address (defaults to SMTP_USER).
- ALERT_TO: the default recipient for send_alert().

When SMTP_HOST is not configured, send_alert() raises RuntimeError
rather than pretending an alert was sent.
"""

import os
import smtplib
from email.message import EmailMessage
from typing import Optional


def _smtp_config() -> dict:
    """Return the SMTP configuration read from the environment."""
    return {
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "sender": os.getenv("ALERT_FROM", "") or os.getenv("SMTP_USER", ""),
        "recipient": os.getenv("ALERT_TO", ""),
    }


def build_alert_message(subject: str, body: str, recipient: Optional[str] = None) -> EmailMessage:
    """Build the alert EmailMessage from the configured sender and recipient.

    Raises RuntimeError when no recipient is configured or supplied.
    """
    config = _smtp_config()
    target = recipient or config["recipient"]
    if not target:
        raise RuntimeError("No alert recipient: set ALERT_TO or pass a recipient")
    message = EmailMessage()
    message["From"] = config["sender"]
    message["To"] = target
    message["Subject"] = subject
    message.set_content(body)
    return message


def send_alert(subject: str, body: str, recipient: Optional[str] = None) -> None:
    """Send one alert email over SMTP with STARTTLS.

    Raises RuntimeError when SMTP_HOST is not configured, so a
    missing alert path is loud instead of silent.
    """
    config = _smtp_config()
    if not config["host"]:
        raise RuntimeError("SMTP not configured: set SMTP_HOST to enable alerts")
    message = build_alert_message(subject, body, recipient)
    with smtplib.SMTP(config["host"], config["port"], timeout=30) as server:
        server.starttls()
        if config["user"]:
            server.login(config["user"], config["password"])
        server.send_message(message)


__all__ = ["send_alert", "build_alert_message"]
