# Unit tests for the deterministic order-normalizer.
# The LLM extracts rough structure from prose; this tool cleans/validates it.

from app.tools.normalize_orders import normalize_orders


def test_normalizes_drug_name_and_dose():
    result = normalize_orders(
        raw_prescriptions=[{"drug": "  Lisinopril ", "dose_mg": "10"}],
    )
    rx = result["prescriptions"][0]
    assert rx["drug"] == "lisinopril"
    assert rx["dose_mg"] == 10.0


def test_drops_entries_without_a_drug_name():
    result = normalize_orders(
        raw_prescriptions=[{"dose_mg": 10}, {"drug": "lisinopril", "dose_mg": 10}],
    )
    assert len(result["prescriptions"]) == 1
    assert result["dropped"] == 1


def test_missing_dose_is_none_not_error():
    result = normalize_orders(raw_prescriptions=[{"drug": "levothyroxine"}])
    assert result["prescriptions"][0]["dose_mg"] is None


def test_non_numeric_dose_becomes_none():
    result = normalize_orders(
        raw_prescriptions=[{"drug": "warfarin", "dose_mg": "as directed"}],
    )
    assert result["prescriptions"][0]["dose_mg"] is None


def test_empty_input_yields_empty_list():
    result = normalize_orders(raw_prescriptions=[])
    assert result["prescriptions"] == []
    assert result["dropped"] == 0
