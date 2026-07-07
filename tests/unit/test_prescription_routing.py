# Tests for the prescription agent's SECURITY-critical routing tool.
# We drive route_prescription directly with a fake ToolContext and a policy
# approval gate — no LLM, no network, no subprocess. This proves the gate can
# never be bypassed, which is the core of the project's security story.

import types

import app.agents.prescription as rx
from app.approval import ApprovalGate


class _FakeCtx:
    """Minimal stand-in for ToolContext: the tool only reads `.state`."""

    def __init__(self, state=None):
        self.state = state or {}


def _order(drug="lisinopril", dose_mg=10.0):
    return {"drug": drug, "dose_mg": dose_mg, "sig": "once daily", "quantity": 30, "refills": 3}


PATIENT = {"name": "Maria Alvarez", "dob": "1970-01-01"}


def test_critical_flag_blocks_send_regardless_of_approval(tmp_path, monkeypatch):
    # An allergy conflict is CRITICAL. Even with an auto-approving gate, the
    # order must be blocked and nothing sent.
    rx.approval_gate = ApprovalGate(auto_approve=True)
    sent = {}
    monkeypatch.setattr(rx, "record_newrx", lambda newrx: sent.setdefault("hit", newrx) or {"status": "accepted"}, raising=False)

    ctx = _FakeCtx(state={"allergies": ["penicillin"]})
    result = rx.route_prescription(_order(drug="amoxicillin"), PATIENT, "CVS #1234", ctx)

    assert result["status"] == "blocked"
    assert any(f["code"] == "ALLERGY_CONFLICT" for f in result["flags"])
    assert "hit" not in sent  # record_newrx must NOT have been called


def test_denied_by_gate_sends_nothing(monkeypatch):
    rx.approval_gate = ApprovalGate(auto_approve=False)  # deny by policy
    sent = {}
    monkeypatch.setattr(rx, "record_newrx", lambda newrx: sent.setdefault("hit", newrx), raising=False)

    result = rx.route_prescription(_order(), PATIENT, "CVS #1234", _FakeCtx())

    assert result["status"] == "denied"
    assert "hit" not in sent


def test_approved_clean_order_is_recorded(monkeypatch):
    rx.approval_gate = ApprovalGate(auto_approve=True)
    captured = {}

    def _fake_record(newrx):
        captured["newrx"] = newrx
        return {"status": "accepted", "message_id": newrx["message_id"]}

    monkeypatch.setattr(rx, "record_newrx", _fake_record, raising=False)

    result = rx.route_prescription(_order(), PATIENT, "CVS #1234", _FakeCtx())

    assert result["status"] == "accepted"
    assert captured["newrx"]["is_mock"] is True
    assert result["message_id"].startswith("MOCK-NEWRX-")
    # The gate recorded exactly one approved decision in its audit trail.
    assert len(rx.approval_gate.audit) == 1
    assert rx.approval_gate.audit[0].approved is True
