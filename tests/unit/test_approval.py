# Unit tests for the human-in-the-loop ApprovalGate — the security backbone.

from app.approval import ApprovalGate


def test_policy_approve_records_audit():
    gate = ApprovalGate(auto_approve=True)
    assert gate.request("submit_newrx", "Send Lisinopril 10mg to CVS #1234") is True
    assert len(gate.audit) == 1
    assert gate.audit[0].approved is True
    assert gate.audit[0].action == "submit_newrx"


def test_policy_deny_blocks_and_records():
    gate = ApprovalGate(auto_approve=False)
    assert gate.request("submit_newrx", "Send high-alert warfarin") is False
    assert gate.audit[0].approved is False


def test_interactive_yes():
    # Inject a canned "y" so no real stdin is touched.
    gate = ApprovalGate(input_fn=lambda _: "y", output_fn=lambda _: None)
    assert gate.request("send_email", "Adherence reminder to patient") is True


def test_interactive_default_is_deny():
    # Empty input (just Enter) must NOT approve — deny-by-default is a safety rule.
    gate = ApprovalGate(input_fn=lambda _: "", output_fn=lambda _: None)
    assert gate.request("send_sms", "Lab results nudge") is False
    assert gate.audit[0].approved is False
