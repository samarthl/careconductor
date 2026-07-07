"""Pharmacy MCP server (MCP layer) — a *mocked* e-prescribing endpoint.

This is the MCP-server layer of CareConductor's three-layer design. It models the
one thing tools and skills must never do inline: cause an external side-effect
(sending a prescription to a pharmacy). By putting it behind a process boundary
we make the "send" explicit, auditable, and — critically — *mocked*.

Every message is written to an append-only audit log under `outbox/` instead of
being transmitted anywhere. A hard safety rail refuses any message not explicitly
marked `is_mock: True`, so this server can never be repurposed to send a real
e-prescription by accident.

Run standalone for a smoke test:  python -m app.mcp.pharmacy_mcp
The prescription agent connects to it over stdio via ADK's McpToolset.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

from mcp.server.fastmcp import FastMCP

# Default outbox lives at the project root; the agent/tests can override it.
_DEFAULT_OUTBOX = pathlib.Path(__file__).resolve().parents[2] / "outbox"


def record_newrx(newrx: dict, outbox: pathlib.Path | None = None) -> dict:
    """Persist a mock NewRx to the outbox audit log. Pure + testable.

    Safety rail: rejects any message not explicitly flagged `is_mock: True`.

    Args:
        newrx: A NewRx-shaped dict (see tools/pharmacy_route.build_newrx).
        outbox: Directory to write into. Defaults to the project `outbox/`.

    Returns:
        {"status": "accepted"|"rejected", "message_id": str, "detail": str}.
    """
    if not newrx.get("is_mock"):
        return {
            "status": "rejected",
            "message_id": newrx.get("message_id", ""),
            "detail": "Refused: message is not flagged is_mock. This server only accepts mocks.",
        }

    outbox = pathlib.Path(outbox) if outbox else _DEFAULT_OUTBOX
    outbox.mkdir(parents=True, exist_ok=True)

    message_id = newrx.get("message_id") or "MOCK-NEWRX-" + hashlib.sha256(
        json.dumps(newrx, sort_keys=True).encode("utf-8")
    ).hexdigest()[:12].upper()

    # Filename uses the deterministic message_id (no clock/random needed).
    path = outbox / f"newrx-{message_id}.json"
    path.write_text(json.dumps(newrx, indent=2))

    return {
        "status": "accepted",
        "message_id": message_id,
        "detail": f"Mock NewRx recorded to {path.name} (NOT transmitted).",
    }


# --- MCP server wiring ---

mcp = FastMCP("pharmacy")


@mcp.tool()
def submit_newrx(newrx: dict) -> dict:
    """Submit a mock NewRx to the pharmacy (writes an audit record; sends nothing).

    Args:
        newrx: A NewRx-shaped dict built by the pharmacy_route tool. Must carry
            is_mock=True or it will be rejected.

    Returns:
        A status dict: {"status", "message_id", "detail"}.
    """
    return record_newrx(newrx)


if __name__ == "__main__":
    mcp.run()
