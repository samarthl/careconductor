# Unit tests for the pharmacy MCP server's core logic.
# We test the pure record/write function directly — no subprocess, no network.

import json

from app.mcp.pharmacy_mcp import record_newrx


def test_record_writes_audit_file(tmp_path):
    newrx = {
        "message_type": "NewRx",
        "message_id": "MOCK-NEWRX-ABC123",
        "is_mock": True,
        "medication": {"drug_description": "lisinopril", "dose_mg": 10},
    }
    result = record_newrx(newrx, outbox=tmp_path)
    assert result["status"] == "accepted"
    assert result["message_id"] == "MOCK-NEWRX-ABC123"

    files = list(tmp_path.glob("newrx-*.json"))
    assert len(files) == 1
    saved = json.loads(files[0].read_text())
    assert saved["message_id"] == "MOCK-NEWRX-ABC123"
    assert saved["is_mock"] is True


def test_record_refuses_non_mock_message(tmp_path):
    # Hard safety rail: the mock server must never accept a message that isn't
    # explicitly marked as a mock. Guards against real e-prescribing by accident.
    real_looking = {"message_type": "NewRx", "message_id": "REAL-1", "is_mock": False}
    result = record_newrx(real_looking, outbox=tmp_path)
    assert result["status"] == "rejected"
    assert list(tmp_path.glob("newrx-*.json")) == []
