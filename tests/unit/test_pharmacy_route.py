# Unit tests for the mock NCPDP NewRx builder / pharmacy router.
# Deterministic, no network — never touches a real pharmacy.

from app.tools.pharmacy_route import build_newrx


def test_builds_newrx_with_core_fields():
    msg = build_newrx(
        prescription={"drug": "lisinopril", "dose_mg": 10, "sig": "1 tab PO daily"},
        patient={"name": "Maria Alvarez", "dob": "1968-03-11"},
        pharmacy="CVS #1234, 500 Elm St",
    )
    assert msg["message_type"] == "NewRx"
    assert msg["medication"]["drug_description"] == "lisinopril"
    assert msg["medication"]["dose_mg"] == 10
    assert msg["patient"]["name"] == "Maria Alvarez"
    assert msg["pharmacy"]["raw"] == "CVS #1234, 500 Elm St"


def test_parses_pharmacy_name_and_store():
    msg = build_newrx(
        prescription={"drug": "amiodarone", "dose_mg": 200},
        patient={"name": "James Okafor"},
        pharmacy="Walgreens #5567, 88 Oak Ave",
    )
    assert msg["pharmacy"]["chain"] == "Walgreens"
    assert msg["pharmacy"]["store_id"] == "5567"


def test_mock_flag_and_message_id_present():
    # Every message must be self-identifying as a mock so it can never be
    # mistaken for a real e-prescription.
    msg = build_newrx(
        prescription={"drug": "lisinopril", "dose_mg": 10},
        patient={"name": "Maria Alvarez"},
        pharmacy="CVS #1234",
    )
    assert msg["is_mock"] is True
    assert msg["message_id"].startswith("MOCK-NEWRX-")


def test_message_id_is_deterministic_for_same_input():
    args = dict(
        prescription={"drug": "lisinopril", "dose_mg": 10},
        patient={"name": "Maria Alvarez"},
        pharmacy="CVS #1234",
    )
    assert build_newrx(**args)["message_id"] == build_newrx(**args)["message_id"]


def test_unknown_pharmacy_format_degrades_gracefully():
    msg = build_newrx(
        prescription={"drug": "lisinopril", "dose_mg": 10},
        patient={"name": "Maria Alvarez"},
        pharmacy="Corner Drug Store",
    )
    assert msg["pharmacy"]["chain"] == "Corner Drug Store"
    assert msg["pharmacy"]["store_id"] is None
