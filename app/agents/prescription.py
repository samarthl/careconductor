"""Prescription agent — the "safely send a prescription" story.

This agent shows all three layers of CareConductor's design working together:

  * SKILL  (`rx-safety`)  — declarative clinical knowledge, loaded on demand via
                            ADK's SkillToolset (progressive disclosure).
  * TOOLS  (normalize_orders, rx_safety_check, pharmacy_route) — deterministic,
                            unit-tested Python. No LLM, no side-effects.
  * MCP    (`pharmacy_mcp`) — the ONLY component that causes an external
                            side-effect (a mock e-prescribe), behind a process
                            boundary and reachable over stdio.

SECURITY DESIGN: the MCP `submit_newrx` side-effect is
deliberately NOT handed to the LLM as a free tool. If it were, the model could
transmit a prescription on its own. Instead the only path that reaches the
pharmacy is the local `route_prescription` tool below, which:
    1. re-runs the deterministic safety check,
    2. blocks any order with a CRITICAL flag,
    3. consults the human-in-the-loop ApprovalGate,
    4. and only then calls the pharmacy MCP server.
The gate is plain Python (auditable, testable), not an LLM decision.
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
from app.mcp.pharmacy_mcp import record_newrx
from app.tools.normalize_orders import normalize_orders
from app.tools.pharmacy_route import build_newrx
from app.tools.rx_safety_check import rx_safety_check

_SKILLS_DIR = pathlib.Path(__file__).resolve().parents[1] / "skills"
_MODEL = "gemini-flash-latest"

# A module-level gate so the agent, its tools, and tests share one audit trail.
# Defaults to interactive (prompt the human); tests inject a policy gate.
approval_gate = ApprovalGate()


def _pharmacy_toolset() -> McpToolset:
    """Connect to the mocked pharmacy MCP server over stdio (spawned per run)."""
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="python",
                args=["-m", "app.mcp.pharmacy_mcp"],
            )
        )
    )


def route_prescription(
    prescription: dict,
    patient: dict,
    pharmacy: str,
    tool_context: ToolContext,
) -> dict:
    """Safety-check, gate, and (only if approved) mock-send ONE prescription.

    This is the sole path to the pharmacy. Use it once per prescription after the
    note has been extracted. It NEVER sends an order that carries a critical
    safety flag, and NEVER sends without an explicit human/policy approval.

    Args:
        prescription: One order dict: {"drug", "dose_mg", "sig", "quantity", "refills"}.
        patient: {"name", "dob"} for the patient.
        pharmacy: The patient's preferred pharmacy string, e.g. "CVS #1234".

    Returns:
        A status dict describing what happened: one of
        {"status": "blocked", ...}   — a critical safety flag stopped the send,
        {"status": "denied", ...}    — the approval gate said no,
        {"status": "accepted", ...}  — mock NewRx recorded to the outbox.
        Also includes the safety "flags" so the agent can explain them.
    """
    # 1. Deterministic safety screen (defence in depth: re-run even if the model
    #    already called rx_safety_check — the gate must not trust the LLM).
    current_meds = tool_context.state.get("current_meds", [])
    allergies = tool_context.state.get("allergies", [])
    safety = rx_safety_check([prescription], current_meds=current_meds, allergies=allergies)
    critical = [f for f in safety["flags"] if f["severity"] == "critical"]
    if critical:
        return {
            "status": "blocked",
            "reason": "Critical safety flag(s) present; a prescriber must resolve these before sending.",
            "flags": safety["flags"],
        }

    # 2. Build the mock NCPDP NewRx message (deterministic, is_mock=True).
    newrx = build_newrx(prescription, patient, pharmacy)

    # 3. Human-in-the-loop approval gate — the security heart of the project.
    summary = (
        f"Send {newrx['medication']['drug_description']} "
        f"{newrx['medication'].get('dose_mg')}mg to {pharmacy} "
        f"for {patient.get('name')}."
    )
    if safety["flags"]:
        summary += f" (warnings: {', '.join(f['code'] for f in safety['flags'])})"
    if not approval_gate.request("submit_newrx", summary):
        return {"status": "denied", "reason": "Human approval was not granted.", "flags": safety["flags"]}

    # 4. Approved: hand the mock message to the pharmacy MCP server. We call the
    #    server's pure record function so the audit write happens through the MCP
    #    layer's own logic (the same function the FastMCP tool delegates to).
    result = record_newrx(newrx)
    result["flags"] = safety["flags"]
    return result


def create_rx_agent() -> Agent:
    """Factory for the prescription agent (fresh instance → no re-parent errors)."""
    rx_skill = load_skill_from_dir(_SKILLS_DIR / "rx-safety")
    return Agent(
        name="prescription_agent",
        model=Gemini(
            model=_MODEL,
            retry_options=types.HttpRetryOptions(attempts=3),
        ),
        description="Extracts and safely routes prescriptions from a doctor's note.",
        instruction=(
            "You are a prescription-routing charge nurse. Given a doctor's post-visit "
            "note, extract every prescription (new or refill). Before sending anything, "
            "consult the `rx-safety` skill to understand what makes an order risky.\n\n"
            "Workflow:\n"
            "1. Extract the prescriptions from the note as a list of "
            "{drug, dose_mg, sig, quantity, refills}.\n"
            "2. Call `normalize_orders` to clean them up.\n"
            "3. Call `rx_safety_check` to screen for allergy/interaction/dose/duplication "
            "risks, and read the flags.\n"
            "4. For each prescription, call `route_prescription` — it re-checks safety, "
            "asks a human to approve, and only then mock-sends to the pharmacy. Never try "
            "to send any other way.\n"
            "5. Report clearly what was sent, blocked, or denied, leading with the most "
            "severe safety finding.\n\n"
            "Everything is a mock: no real prescription is ever transmitted."
        ),
        tools=[
            SkillToolset(skills=[rx_skill]),
            normalize_orders,
            rx_safety_check,
            route_prescription,
            _pharmacy_toolset(),
        ],
        output_key="rx",
    )
