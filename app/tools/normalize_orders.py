"""Deterministic order normalizer for the Prescription agent (Tool layer).

Division of labor in CareConductor: the LLM reads the doctor's prose and pulls
out rough prescription structure (that's genuinely a language task). This pure
function then *normalizes and validates* that structure — lowercasing drug
names, coercing doses to numbers, dropping unusable entries — so that the
downstream safety check and NewRx builder receive clean, predictable input.

Keeping normalization here (not in the prompt) makes it unit-testable and
reproducible, which is the whole point of the Tool layer.
"""

from __future__ import annotations


def _to_float(value) -> float | None:
    """Coerce a dose to float; return None for missing/non-numeric values."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_orders(raw_prescriptions: list[dict]) -> dict:
    """Clean and validate LLM-extracted prescription structures.

    Args:
        raw_prescriptions: Rough dicts from the LLM, e.g.
            [{"drug": " Lisinopril ", "dose_mg": "10", "sig": "1 tab daily"}].

    Returns:
        {"prescriptions": [normalized dicts], "dropped": int}. Entries lacking a
        usable drug name are dropped and counted (surfaced so the agent can warn).
    """
    normalized: list[dict] = []
    dropped = 0

    for raw in raw_prescriptions:
        drug = (raw.get("drug") or "").strip().lower()
        if not drug:
            dropped += 1
            continue
        normalized.append(
            {
                "drug": drug,
                "dose_mg": _to_float(raw.get("dose_mg")),
                "sig": (raw.get("sig") or "").strip(),
                "quantity": raw.get("quantity"),
                "refills": raw.get("refills", 0),
            }
        )

    return {"prescriptions": normalized, "dropped": dropped}
