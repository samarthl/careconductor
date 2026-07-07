"""Deterministic prescription-safety checker for the Prescription agent.

This is the *Tool* layer of CareConductor's three-layer design: the LLM does the
messy job of extracting orders from free text, and this pure-Python function does
the reproducible, unit-testable safety validation. No LLM, no network — the same
input always yields the same flags, which is exactly what a safety check needs.

The knowledge base below is a small, ILLUSTRATIVE mock. It is NOT a clinically
validated formulary and must never be treated as one; this project never claims
clinical validity. The declarative *why* — how a nurse
should reason about these classes — lives in the `rx-safety` SKILL.md; this file
is only the deterministic *how*.
"""

from __future__ import annotations

# --- Mock clinical knowledge (illustrative only — NOT clinically validated) ---

# High-alert medications: drugs where an error carries heightened risk of harm.
# (A tiny subset inspired by ISMP's high-alert list, for demo purposes.)
_HIGH_ALERT_MEDS = {
    "warfarin",
    "amiodarone",
    "insulin",
    "heparin",
    "methotrexate",
    "digoxin",
}

# Pairwise drug-drug interactions we flag. Keyed by a frozenset of the two names.
_INTERACTIONS = {
    frozenset({"amiodarone", "warfarin"}): (
        "Amiodarone inhibits warfarin metabolism, raising bleeding risk (major)."
    ),
    frozenset({"warfarin", "aspirin"}): (
        "Concurrent warfarin + aspirin increases bleeding risk (major)."
    ),
    frozenset({"digoxin", "amiodarone"}): (
        "Amiodarone raises digoxin levels, risking toxicity (major)."
    ),
}

# Therapeutic classes — prescribing two members of one class is a duplication.
_THERAPEUTIC_CLASSES = {
    "ace_inhibitor": {"lisinopril", "enalapril", "ramipril", "captopril", "benazepril"},
    "statin": {"atorvastatin", "simvastatin", "rosuvastatin", "pravastatin"},
    "ppi": {"omeprazole", "esomeprazole", "pantoprazole", "lansoprazole"},
}

# Simple max-daily-dose ceilings (mg/day) for dose-range sanity checks.
_MAX_DAILY_DOSE_MG = {
    "lisinopril": 40,
    "amlodipine": 10,
    "atorvastatin": 80,
    "levothyroxine": 0.3,  # 300 mcg
    "amiodarone": 400,
    "warfarin": 20,
}

# Known cross-reactivity: allergy -> drugs that conflict with it.
_ALLERGY_CONFLICTS = {
    "penicillin": {"amoxicillin", "ampicillin", "penicillin", "piperacillin"},
    "sulfa": {"sulfamethoxazole", "sulfadiazine"},
    "aspirin": {"aspirin", "ibuprofen", "naproxen"},  # NSAID cross-sensitivity
}


def _norm(name: str) -> str:
    """Normalize a drug name: lowercase, trimmed, first token only.

    Extraction is fuzzy, so `current_meds` may arrive as "Warfarin 5 MG daily".
    We compare on the leading drug token.
    """
    return name.strip().lower().split()[0] if name and name.strip() else ""


def rx_safety_check(
    prescriptions: list[dict],
    current_meds: list[str] | None = None,
    allergies: list[str] | None = None,
) -> dict:
    """Screen new prescriptions for safety flags before they are sent.

    Args:
        prescriptions: New orders, each a dict with keys "drug" (str) and
            optional "dose_mg" (number).
        current_meds: Free-text list of the patient's existing medications
            (e.g. ["warfarin 5 mg daily"]). Used for interaction and
            duplication checks.
        allergies: Free-text list of the patient's allergies (e.g. ["penicillin"]).

    Returns:
        A dict with:
          - "flags": list of {code, severity, drug, detail} findings.
          - "requires_review": True if any flag needs human attention.
        `code` is one of ALLERGY_CONFLICT, DRUG_INTERACTION, HIGH_ALERT_MED,
        DOSE_OUT_OF_RANGE, THERAPEUTIC_DUPLICATION. `severity` is
        critical | warning | info.
    """
    current_meds = current_meds or []
    allergies = allergies or []

    existing = {_norm(m) for m in current_meds if _norm(m)}
    allergy_set = {_norm(a) for a in allergies if _norm(a)}
    flags: list[dict] = []

    for rx in prescriptions:
        drug = _norm(rx.get("drug", ""))
        if not drug:
            continue
        dose = rx.get("dose_mg")

        # 1. Allergy conflict — the most severe class, always blocking.
        for allergy in allergy_set:
            if drug in _ALLERGY_CONFLICTS.get(allergy, set()):
                flags.append(
                    {
                        "code": "ALLERGY_CONFLICT",
                        "severity": "critical",
                        "drug": drug,
                        "detail": f"{drug} conflicts with documented {allergy} allergy.",
                    }
                )

        # 2. Drug-drug interaction against existing meds.
        for med in existing:
            detail = _INTERACTIONS.get(frozenset({drug, med}))
            if detail:
                flags.append(
                    {
                        "code": "DRUG_INTERACTION",
                        "severity": "critical",
                        "drug": drug,
                        "detail": f"{drug} + {med}: {detail}",
                    }
                )

        # 3. High-alert medication.
        if drug in _HIGH_ALERT_MEDS:
            flags.append(
                {
                    "code": "HIGH_ALERT_MED",
                    "severity": "warning",
                    "drug": drug,
                    "detail": f"{drug} is a high-alert medication; double-check dose and indication.",
                }
            )

        # 4. Dose out of range.
        ceiling = _MAX_DAILY_DOSE_MG.get(drug)
        if ceiling is not None and dose is not None and dose > ceiling:
            flags.append(
                {
                    "code": "DOSE_OUT_OF_RANGE",
                    "severity": "warning",
                    "drug": drug,
                    "detail": f"{drug} {dose} mg/day exceeds typical max of {ceiling} mg/day.",
                }
            )

        # 5. Therapeutic duplication with an existing med in the same class.
        for members in _THERAPEUTIC_CLASSES.values():
            if drug in members and (existing & members) - {drug}:
                dup = ", ".join(sorted((existing & members) - {drug}))
                flags.append(
                    {
                        "code": "THERAPEUTIC_DUPLICATION",
                        "severity": "warning",
                        "drug": drug,
                        "detail": f"{drug} duplicates existing same-class med(s): {dup}.",
                    }
                )

    return {"flags": flags, "requires_review": len(flags) > 0}
