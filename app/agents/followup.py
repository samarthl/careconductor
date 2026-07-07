"""Follow-up agent — the "never drop a thread" story.

This agent consumes the orders the extractor agents wrote to session state and
turns them into correctly-dated patient reminders. Like the prescription agent,
it demonstrates all three layers of CareConductor's design:

  * SKILL  (`followup-protocols`) — declarative cadence knowledge (new Rx → day-7
                            adherence, lab → day-3 nudge, biopsy → T-1 prep +
                            day-10 results), loaded on demand via SkillToolset.
  * TOOL   (compute_followups) — deterministic date math against an injectable
                            SimulatedClock. No LLM, no side-effects, unit-tested.
  * MCP    (`notify_mcp`)  — the ONLY component that "sends" (a mock email/SMS),
                            behind a process boundary over stdio.

SECURITY DESIGN (mirrors the prescription agent): the MCP send tools are NOT
handed to the LLM directly. The only path that reaches the notification server is
the local `deliver_followups` tool below, which consults the human-in-the-loop
ApprovalGate before recording anything and only ever delivers reminders that are
actually due. The gate is plain, auditable Python — not an LLM decision.
"""

from __future__ import annotations

import pathlib

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.skills import load_skill_from_dir
from google.adk.tools import ToolContext
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.adk.tools.skill_toolset import SkillToolset
from google.genai import types
from mcp import StdioServerParameters

from app.approval import ApprovalGate
from app.clock import SimulatedClock
from app.mcp.notify_mcp import record_message
from app.tools.followup_schedule import compute_followups

_SKILLS_DIR = pathlib.Path(__file__).resolve().parents[1] / "skills"
_MODEL = "gemini-flash-latest"

# A module-level gate so the agent, its tools, and tests share one audit trail.
# Defaults to interactive (prompt the human); tests inject a policy gate.
approval_gate = ApprovalGate()


def _notify_toolset() -> McpToolset:
    """Connect to the mocked notification MCP server over stdio (spawned per run)."""
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="python",
                args=["-m", "app.mcp.notify_mcp"],
            )
        )
    )


def schedule_followups(recipient_email: str, recipient_phone: str, tool_context: ToolContext) -> dict:
    """Compute the follow-up reminder schedule for this visit's orders.

    Reads the extractor agents' orders (`rx`, `labs`, `procs`) from session state
    and returns the full reminder schedule without sending anything. Call this
    first to see what is due now versus scheduled for later.

    Args:
        recipient_email: The patient's email address (for email reminders).
        recipient_phone: The patient's phone number (for SMS reminders).

    Returns:
        {"reminders": [ {kind, due_date, is_due, channel, subject, body}, ... ],
         "recipient_email", "recipient_phone"}.
    """
    orders = {
        "rx": tool_context.state.get("rx", []),
        "labs": tool_context.state.get("labs", []),
        "procs": tool_context.state.get("procs", []),
    }
    reminders = compute_followups(orders)
    # Stash the recipients so deliver_followups can address the messages.
    tool_context.state["followup_recipients"] = {
        "email": recipient_email,
        "sms": recipient_phone,
    }
    tool_context.state["followup_schedule"] = reminders
    return {
        "reminders": reminders,
        "recipient_email": recipient_email,
        "recipient_phone": recipient_phone,
    }


def deliver_followups(tool_context: ToolContext) -> dict:
    """Mock-send every reminder that is currently DUE, behind the approval gate.

    This is the sole path to the notification server. It delivers only reminders
    whose `is_due` is true (future ones stay scheduled), asks the human to approve
    the batch, and only then records each message via the notification MCP layer.

    Returns:
        A status dict: one of
        {"status": "denied", ...}   — the approval gate said no; nothing sent,
        {"status": "delivered", "sent": [...], "scheduled": [...]}  — mock sends
        recorded to the outbox, plus the reminders left scheduled for later.
    """
    reminders = tool_context.state.get("followup_schedule") or []
    recipients = tool_context.state.get("followup_recipients", {})
    due = [r for r in reminders if r.get("is_due")]
    scheduled = [r for r in reminders if not r.get("is_due")]

    if not due:
        return {"status": "delivered", "sent": [], "scheduled": scheduled,
                "detail": "No reminders are due yet; all are scheduled for later."}

    # Human-in-the-loop approval gate before any (mock) contact.
    summary = f"Send {len(due)} due reminder(s): {', '.join(r['kind'] for r in due)}."
    if not approval_gate.request("send_reminders", summary):
        return {"status": "denied", "reason": "Human approval was not granted.",
                "scheduled": scheduled}

    sent = []
    for r in due:
        channel = r["channel"]
        to = recipients.get(channel, "")
        message = {"channel": channel, "to": to, "body": r["body"], "is_mock": True}
        if channel == "email":
            message["subject"] = r["subject"]
        result = record_message(message)
        sent.append({"kind": r["kind"], "channel": channel, "result": result})

    return {"status": "delivered", "sent": sent, "scheduled": scheduled}


def create_followup_agent() -> Agent:
    """Factory for the follow-up agent (fresh instance → no re-parent errors)."""
    followup_skill = load_skill_from_dir(_SKILLS_DIR / "followup-protocols")
    return Agent(
        name="followup_agent",
        model=Gemini(
            model=_MODEL,
            retry_options=types.HttpRetryOptions(attempts=3),
        ),
        description="Schedules and mock-sends after-visit follow-up reminders from a visit's orders.",
        instruction=(
            "You are an after-visit follow-up coordinator. The visit's orders are in "
            "state as {rx?}, {labs?}, and {procs?}. Your job is to make sure no follow-up "
            "thread is ever dropped. Consult the `followup-protocols` skill to understand "
            "the reminder cadence and channels.\n\n"
            "Workflow:\n"
            "1. Call `schedule_followups` with the patient's email and phone to compute "
            "the full reminder schedule (what is due now versus scheduled for later).\n"
            "2. Call `deliver_followups` — it asks a human to approve, then mock-sends "
            "only the reminders that are currently due, through the notification server. "
            "Never try to send any other way.\n"
            "3. Report the schedule clearly: what was sent now versus scheduled for later, "
            "grouped by purpose.\n\n"
            "Everything is a mock: no real email or SMS is ever transmitted."
        ),
        tools=[
            SkillToolset(skills=[followup_skill]),
            schedule_followups,
            deliver_followups,
            _notify_toolset(),
        ],
        output_key="followup_schedule_report",
    )
