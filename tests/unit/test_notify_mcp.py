# Unit tests for the notification MCP server's core logic.
# We test the pure record/write function directly — no subprocess, no network,
# and (critically) no real email or SMS is ever sent.

import json

from app.mcp.notify_mcp import record_message


def test_records_email_to_outbox(tmp_path):
    msg = {
        "channel": "email",
        "to": "maria@example.com",
        "subject": "Time for your adherence check",
        "body": "Please confirm you are taking your lisinopril.",
        "is_mock": True,
    }
    result = record_message(msg, outbox=tmp_path)
    assert result["status"] == "accepted"
    assert result["channel"] == "email"

    files = list(tmp_path.glob("email-*.json"))
    assert len(files) == 1
    saved = json.loads(files[0].read_text())
    assert saved["to"] == "maria@example.com"
    assert saved["is_mock"] is True


def test_records_sms_to_outbox(tmp_path):
    msg = {"channel": "sms", "to": "+15551234567", "body": "Lab reminder", "is_mock": True}
    result = record_message(msg, outbox=tmp_path)
    assert result["status"] == "accepted"
    assert result["channel"] == "sms"
    assert len(list(tmp_path.glob("sms-*.json"))) == 1


def test_refuses_non_mock_message(tmp_path):
    # Hard safety rail: never deliver a message not explicitly flagged is_mock.
    real_looking = {"channel": "email", "to": "x@y.com", "body": "hi", "is_mock": False}
    result = record_message(real_looking, outbox=tmp_path)
    assert result["status"] == "rejected"
    assert list(tmp_path.glob("*.json")) == []


def test_rejects_unknown_channel(tmp_path):
    result = record_message({"channel": "fax", "to": "x", "body": "y", "is_mock": True}, outbox=tmp_path)
    assert result["status"] == "rejected"
    assert list(tmp_path.glob("*.json")) == []
