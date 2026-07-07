"""Notification MCP server (MCP layer) — a *mocked* email/SMS gateway.

This is the second MCP-server layer of CareConductor. Like the pharmacy server,
it models an external side-effect the tools and skills must never do inline:
contacting a patient. Every "send" is written to an append-only outbox instead
of being transmitted, and a hard safety rail refuses any message not explicitly
flagged `is_mock: True`, so this server can never contact a real person.

Run standalone for a smoke test:  python -m app.mcp.notify_mcp
The follow-up agent connects to it over stdio via ADK's McpToolset.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

from mcp.server.fastmcp import FastMCP

_DEFAULT_OUTBOX = pathlib.Path(__file__).resolve().parents[2] / "outbox"
_SUPPORTED_CHANNELS = ("email", "sms")


def record_message(message: dict, outbox: pathlib.Path | None = None) -> dict:
    """Persist a mock email/SMS to the outbox. Pure + testable.

    Safety rail: rejects any message not explicitly flagged `is_mock: True`, and
    any channel other than email/sms.

    Args:
        message: {"channel": "email"|"sms", "to": str, "body": str,
            "subject": str (email only), "is_mock": True, ...}.
        outbox: Directory to write into. Defaults to the project `outbox/`.

    Returns:
        {"status": "accepted"|"rejected", "channel": str, "detail": str}.
    """
    channel = message.get("channel", "")

    if not message.get("is_mock"):
        return {
            "status": "rejected",
            "channel": channel,
            "detail": "Refused: message is not flagged is_mock. This server only sends mocks.",
        }
    if channel not in _SUPPORTED_CHANNELS:
        return {
            "status": "rejected",
            "channel": channel,
            "detail": f"Refused: unsupported channel {channel!r}. Use one of {_SUPPORTED_CHANNELS}.",
        }

    outbox = pathlib.Path(outbox) if outbox else _DEFAULT_OUTBOX
    outbox.mkdir(parents=True, exist_ok=True)

    # Deterministic filename from content — no clock/random needed.
    digest = hashlib.sha256(
        json.dumps(message, sort_keys=True).encode("utf-8")
    ).hexdigest()[:12].upper()
    path = outbox / f"{channel}-{digest}.json"
    path.write_text(json.dumps(message, indent=2))

    return {
        "status": "accepted",
        "channel": channel,
        "detail": f"Mock {channel} recorded to {path.name} (NOT transmitted).",
    }


# --- MCP server wiring ---

mcp = FastMCP("notify")


@mcp.tool()
def send_email(to: str, subject: str, body: str) -> dict:
    """Send a mock email to a patient (writes an outbox record; sends nothing).

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Email body text.

    Returns:
        A status dict: {"status", "channel", "detail"}.
    """
    return record_message(
        {"channel": "email", "to": to, "subject": subject, "body": body, "is_mock": True}
    )


@mcp.tool()
def send_sms(to: str, body: str) -> dict:
    """Send a mock SMS to a patient (writes an outbox record; sends nothing).

    Args:
        to: Recipient phone number.
        body: SMS body text.

    Returns:
        A status dict: {"status", "channel", "detail"}.
    """
    return record_message({"channel": "sms", "to": to, "body": body, "is_mock": True})


if __name__ == "__main__":
    mcp.run()
