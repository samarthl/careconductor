# Unit tests for the deterministic prescription safety engine.
# Pure, rule-based, no LLM/network — every flag must be reproducible.

from app.tools.rx_safety_check import rx_safety_check


def _rx(name, dose_mg=None):
    return {"drug": name, "dose_mg": dose_mg}


def test_allergy_conflict_is_flagged():
    result = rx_safety_check(
        prescriptions=[_rx("amoxicillin", 500)],
        current_meds=[],
        allergies=["penicillin"],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "ALLERGY_CONFLICT" in codes
    # An allergy conflict is the most severe class — must be blocking.
    assert any(f["severity"] == "critical" for f in result["flags"])
    assert result["requires_review"] is True


def test_amiodarone_warfarin_interaction_is_flagged():
    # The full_visit.txt scenario: adding amiodarone to a warfarin patient.
    result = rx_safety_check(
        prescriptions=[_rx("amiodarone", 200)],
        current_meds=["warfarin 5 mg daily"],
        allergies=[],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "DRUG_INTERACTION" in codes


def test_high_alert_med_is_flagged():
    result = rx_safety_check(
        prescriptions=[_rx("warfarin", 5)],
        current_meds=[],
        allergies=[],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "HIGH_ALERT_MED" in codes


def test_dose_out_of_range_is_flagged():
    # Lisinopril max is 40 mg/day; 200 mg is clearly out of range.
    result = rx_safety_check(
        prescriptions=[_rx("lisinopril", 200)],
        current_meds=[],
        allergies=[],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "DOSE_OUT_OF_RANGE" in codes


def test_therapeutic_duplication_is_flagged():
    # Prescribing lisinopril when patient already takes enalapril (both ACE inhibitors).
    result = rx_safety_check(
        prescriptions=[_rx("lisinopril", 10)],
        current_meds=["enalapril 10 mg daily"],
        allergies=[],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "THERAPEUTIC_DUPLICATION" in codes


def test_clean_prescription_has_no_flags():
    # Lisinopril at a normal dose, no allergies, no interacting meds.
    result = rx_safety_check(
        prescriptions=[_rx("lisinopril", 10)],
        current_meds=[],
        allergies=["penicillin"],
    )
    assert result["flags"] == []
    assert result["requires_review"] is False


def test_case_and_whitespace_insensitive():
    # Extraction is fuzzy; the checker must normalize names.
    result = rx_safety_check(
        prescriptions=[_rx("  AMIODARONE  ", 200)],
        current_meds=["Warfarin 5 MG"],
        allergies=[],
    )
    codes = {f["code"] for f in result["flags"]}
    assert "DRUG_INTERACTION" in codes
