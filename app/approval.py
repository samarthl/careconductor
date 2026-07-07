# Copyright 2026 CareConductor.
#
# Human-in-the-loop approval gate. This is the heart of the project's SECURITY
# story: no external side-effect — no prescription
# transmitted, no notification sent — may fire without an explicit human OK.
#
# The gate is deliberately a plain, deterministic Python function (not an LLM
# decision) so it is auditable and unit-testable. It supports two modes:
#   * interactive  — prompt a human on the console (real charge-nurse workflow),
#   * policy       — a pre-set decision, used by tests and non-interactive demos
#                    so the pipeline can run end-to-end without blocking on stdin.
#
# Every decision is recorded in an in-memory audit trail that the MCP servers and
# tests can inspect to prove the gate was actually consulted before a "send".

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable


@dataclasses.dataclass
class ApprovalDecision:
    """The outcome of a single approval check, for the audit trail."""

    action: str          # e.g. "submit_newrx", "send_email"
    summary: str         # human-readable description of what is about to happen
    approved: bool
    reason: str = ""     # optional note (e.g. "auto-approved by policy")


class ApprovalGate:
    """Guards every external side-effect behind a human (or policy) decision.

    Args:
        auto_approve: when set (True/False), skip the console prompt and use this
            decision for every request. ``None`` means prompt interactively.
        prompt_fn / input_fn: injection points so tests can drive the gate without
            real stdin/stdout.
    """

    def __init__(
        self,
        auto_approve: bool | None = None,
        *,
        input_fn: Callable[[str], str] | None = None,
        output_fn: Callable[[str], None] | None = None,
    ) -> None:
        self._auto = auto_approve
        self._input = input_fn or input
        self._output = output_fn or (lambda msg: print(msg, file=sys.stderr))
        self.audit: list[ApprovalDecision] = []

    def request(self, action: str, summary: str) -> bool:
        """Ask for approval of ``action`` described by ``summary``.

        Returns True if approved. Records the decision in ``self.audit`` either
        way, so a caller (or test) can prove nothing was sent unapproved.
        """
        if self._auto is not None:
            decision = ApprovalDecision(
                action=action,
                summary=summary,
                approved=self._auto,
                reason="auto-approved by policy" if self._auto else "auto-denied by policy",
            )
            self.audit.append(decision)
            return decision.approved

        # Interactive path: show what is about to happen and require an explicit y/N.
        self._output(f"\n[APPROVAL REQUIRED] {action}\n  {summary}")
        answer = self._input("  Approve and send? [y/N]: ").strip().lower()
        approved = answer in ("y", "yes")
        self.audit.append(
            ApprovalDecision(action=action, summary=summary, approved=approved)
        )
        return approved
