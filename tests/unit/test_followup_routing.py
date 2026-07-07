# Tests for the follow-up agent's SECURITY-critical delivery tool.
# We drive schedule_followups + deliver_followups directly with a fake
# ToolContext and a policy approval gate — no LLM, no network, no subprocess.
# This proves the notify MCP is only ever reached after the human gate approves,
# and only for reminders that are actually due (future ones stay scheduled).

import app.agents.followup as fu
from app.approval import ApprovalGate


class _FakeCtx:
    """Minimal stand-in for ToolContext: the tools only read/write `.state`."""

    def __init__(self, state=None):
        self.state = state or {}


PATIENT_EMAIL = "maria@example.test"
PATIENT_PHONE = "+15550100"


def test_schedule_reads_orders_and_stashes_recipients():
    # A brand-new Rx schedules a day-7 adherence SMS that is not yet due today.
    ctx = _FakeCtx(state={"rx": [{"drug": "lisinopril", "type": "new"}]})
    result = fu.schedule_followups(PATIENT_EMAIL, PATIENT_PHONE, ctx)

    assert len(result["reminders"]) == 1
    assert result["reminders"][0]["kind"] == "rx_adherence"
    assert result["reminders"][0]["is_due"] is False  # day-7, not the visit day
    # Recipients are stashed for deliver_followups to address the messages.
    assert ctx.state["followup_recipients"] == {"email": PATIENT_EMAIL, "sms": PATIENT_PHONE}


def test_denied_by_gate_sends_nothing(monkeypatch):
    fu.approval_gate = ApprovalGate(auto_approve=False)  # deny by policy
    sent = {}
    monkeypatch.setattr(fu, "record_message", lambda msg, outbox=None: sent.setdefault("hit", msg), raising=False)

    # A due reminder in state so there is something the gate could send.
    ctx = _FakeCtx(state={
        "followup_schedule": [{"kind": "rx_adherence", "channel": "sms", "is_due": True, "body": "hi"}],
        "followup_recipients": {"sms": PATIENT_PHONE},
    })
    result = fu.deliver_followups(ctx)

    assert result["status"] == "denied"
    assert "hit" not in sent  # record_message must NOT have been called


def test_future_reminders_are_scheduled_not_sent(monkeypatch):
    fu.approval_gate = ApprovalGate(auto_approve=True)  # gate would approve
    sent = {}
    monkeypatch.setattr(fu, "record_message", lambda msg, outbox=None: sent.setdefault("hit", msg), raising=False)

    ctx = _FakeCtx(state={
        "followup_schedule": [{"kind": "rx_adherence", "channel": "sms", "is_due": False, "body": "hi"}],
        "followup_recipients": {"sms": PATIENT_PHONE},
    })
    result = fu.deliver_followups(ctx)

    assert result["status"] == "delivered"
    assert result["sent"] == []
    assert len(result["scheduled"]) == 1
    assert "hit" not in sent  # nothing due → notify MCP never touched


def test_approved_due_reminders_are_recorded(monkeypatch):
    fu.approval_gate = ApprovalGate(auto_approve=True)
    captured = []
    monkeypatch.setattr(
        fu, "record_message",
        lambda msg, outbox=None: captured.append(msg) or {"status": "sent"},
        raising=False,
    )

    ctx = _FakeCtx(state={
        "followup_schedule": [
            {"kind": "rx_adherence", "channel": "sms", "is_due": True, "subject": "s", "body": "sms body"},
            {"kind": "lab_results_nudge", "channel": "email", "is_due": True, "subject": "Your lab results", "body": "email body"},
        ],
        "followup_recipients": {"sms": PATIENT_PHONE, "email": PATIENT_EMAIL},
    })
    result = fu.deliver_followups(ctx)

    assert result["status"] == "delivered"
    assert len(result["sent"]) == 2
    # Every recorded message is flagged as a mock (the MCP layer's safety rail).
    assert all(m["is_mock"] is True for m in captured)
    # Email carries a subject; SMS does not.
    email_msg = next(m for m in captured if m["channel"] == "email")
    sms_msg = next(m for m in captured if m["channel"] == "sms")
    assert email_msg["subject"] == "Your lab results"
    assert "subject" not in sms_msg
    # The gate recorded exactly one approved decision in its audit trail.
    assert len(fu.approval_gate.audit) == 1
    assert fu.approval_gate.audit[0].approved is True
