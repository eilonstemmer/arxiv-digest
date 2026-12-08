"""Outgoing email: Azure Communication Services when configured, else printed to the log (dev/tests)."""
from __future__ import annotations

import logging
import os

ACS = os.environ.get("ACS_CONNECTION_STRING", "")
SENDER = os.environ.get("MAIL_FROM", "")
OUTBOX: list[dict[str, str]] = []  # every message, for tests and the log
log = logging.getLogger("mail")


def send(to: str, subject: str, text: str) -> None:
    OUTBOX.append({"to": to, "subject": subject, "text": text})
    if not (ACS and SENDER):
        log.warning("mail not configured; would send to %s: %s", to, subject)
        return
    from azure.communication.email import EmailClient
    html = "<div dir='rtl' style='font-family:Arial,sans-serif;font-size:16px'>" + \
        text.replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br>") + "</div>"
    EmailClient.from_connection_string(ACS).begin_send({
        "senderAddress": SENDER,
        "recipients": {"to": [{"address": to}]},
        "content": {"subject": subject, "plainText": text, "html": html},
    })  # fire and forget: don't block the request on delivery
