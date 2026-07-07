"""Mock NCPDP NewRx builder for the Prescription agent (Tool layer).

Real e-prescribing rides on the NCPDP SCRIPT standard over Surescripts. That is
out of scope here, so this tool builds a
*structurally-faithful mock* of a NewRx message and stamps it clearly as a mock.
The actual (fake) "transmission" happens in `mcp/pharmacy_mcp.py` behind a
process boundary; this function only assembles and routes the message.

Pure Python, deterministic, unit-testable — no network, no real pharmacy.
"""

from __future__ import annotations

import hashlib
import re

# Chains we can recognize from a free-text pharmacy string like "CVS #1234, 500 Elm St".
_KNOWN_CHAINS = ("CVS", "Walgreens", "Walmart", "Rite Aid", "Costco")


def _parse_pharmacy(pharmacy: str) -> dict:
    """Best-effort parse of a free-text pharmacy string into chain + store id."""
    raw = pharmacy.strip()
    chain = raw
    store_id = None

    for known in _KNOWN_CHAINS:
        if known.lower() in raw.lower():
            chain = known
            break

    match = re.search(r"#\s*(\d+)", raw)
    if match:
        store_id = match.group(1)

    return {"raw": raw, "chain": chain, "store_id": store_id}


def build_newrx(prescription: dict, patient: dict, pharmacy: str) -> dict:
    """Assemble a mock NCPDP NewRx message routed to the patient's pharmacy.

    Args:
        prescription: {"drug": str, "dose_mg": number, "sig": str (optional), ...}.
        patient: {"name": str, "dob": str (optional), ...}.
        pharmacy: Free-text preferred-pharmacy string from the note.

    Returns:
        A NewRx-shaped dict. Every message carries `is_mock: True` and a
        deterministic `message_id` prefixed "MOCK-NEWRX-" so it can never be
        confused with a real transmission.
    """
    parsed = _parse_pharmacy(pharmacy)

    medication = {
        "drug_description": prescription.get("drug"),
        "dose_mg": prescription.get("dose_mg"),
        "sig": prescription.get("sig", ""),
        "quantity": prescription.get("quantity"),
        "refills": prescription.get("refills", 0),
    }

    # Deterministic id from the message content — same order -> same id
    # (helps dedupe and makes tests reproducible; no clock/random needed).
    fingerprint = f"{patient.get('name')}|{medication['drug_description']}|{medication['dose_mg']}|{parsed['raw']}"
    digest = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:12].upper()

    return {
        "message_type": "NewRx",
        "message_id": f"MOCK-NEWRX-{digest}",
        "is_mock": True,
        "patient": {"name": patient.get("name"), "dob": patient.get("dob")},
        "medication": medication,
        "pharmacy": parsed,
    }
