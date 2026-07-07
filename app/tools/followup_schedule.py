"""Follow-up scheduler for the Follow-up agent (Tool layer).

This is the deterministic heart of "never drop a thread." Given the orders the
extractor agents wrote to session.state, it computes exactly *when* each
follow-up should reach the patient, measured against an injectable
``SimulatedClock``. No LLM, no network: the same orders + same clock always
produce the same reminder set, which is what makes it unit-testable.

The declarative *why* — the cadence rules and message tone — lives in the
`followup-protocols` SKILL.md; this file is only the reproducible date math.

Cadence rules (illustrative, not clinical guidance):
  * new prescription     → adherence check    at day 7
  * lab order            → results nudge       at day 3
  * procedure (biopsy…)  → prep reminder       at procedure date − 1
                           results follow-up   at procedure date + 10
"""

from __future__ import annotations

import datetime

from app.clock import SimulatedClock

# Cadence offsets in days (relative to "today", the visit date).
_RX_ADHERENCE_DAYS = 7
_LAB_NUDGE_DAYS = 3
# Procedure reminders are relative to the scheduled procedure date, not today.
_PROC_PREP_DAYS = -1
_PROC_RESULTS_DAYS = 10


def _reminder(kind: str, due: datetime.date, channel: str, subject: str, body: str, as_of: datetime.date) -> dict:
    """Assemble one reminder object with a computed due date and due flag."""
    return {
        "kind": kind,
        "due_date": due.isoformat(),
        "is_due": due <= as_of,  # has this reminder's date arrived as of the check date?
        "channel": channel,
        "subject": subject,
        "body": body,
    }


def compute_followups(
    orders: dict,
    clock: SimulatedClock | None = None,
    as_of: SimulatedClock | None = None,
) -> list[dict]:
    """Compute the set of follow-up reminders implied by a bundle of orders.

    Due dates are anchored to the *visit* date (``clock``). Whether each reminder
    has come due is evaluated against the *check* date (``as_of``) — separating
    the two is what lets a test advance "now" past a fixed reminder date and see
    ``is_due`` flip, proving reminders are date-driven, not fired blindly.

    Args:
        orders: The extractor agents' outputs, any of:
            {"rx": [{"drug", "type": "new"|"refill"}, ...],
             "labs": [{"test"}, ...],
             "procs": [{"procedure", "date": "YYYY-MM-DD"}, ...]}.
            Missing keys are treated as empty.
        clock: Visit-date clock that anchors reminder due dates. Defaults to the
            project reference date so demo output is reproducible.
        as_of: The date to evaluate "is this reminder due yet?" against. Defaults
            to ``clock`` (i.e. checking on the visit day — nothing future is due).

    Returns:
        A list of reminder dicts, each:
        {"kind", "due_date", "is_due", "channel", "subject", "body"}.
        `kind` is one of rx_adherence | lab_results_nudge | procedure_prep |
        procedure_results.
    """
    clock = clock or SimulatedClock()
    today = (as_of or clock).today()
    reminders: list[dict] = []

    # New prescriptions → day-7 adherence check (refills are continuations, skipped).
    for rx in orders.get("rx", []) or []:
        if rx.get("type", "new") != "new":
            continue
        drug = rx.get("drug", "your new medication")
        reminders.append(
            _reminder(
                "rx_adherence",
                clock.plus_days(_RX_ADHERENCE_DAYS),
                channel="sms",
                subject="Checking in on your new medication",
                body=f"It's been a week since you started {drug}. How is it going? Reply if you have side effects or questions.",
                as_of=today,
            )
        )

    # Lab orders → day-3 "results pending" nudge.
    for lab in orders.get("labs", []) or []:
        test = lab.get("test", "your lab test")
        reminders.append(
            _reminder(
                "lab_results_nudge",
                clock.plus_days(_LAB_NUDGE_DAYS),
                channel="email",
                subject="Your lab results",
                body=f"If you haven't completed your {test} yet, please visit the lab. We'll follow up once results are in.",
                as_of=today,
            )
        )

    # Procedures (e.g. biopsy) → prep at T-1 and a results follow-up at T+10.
    for proc in orders.get("procs", []) or []:
        name = proc.get("procedure", "your procedure")
        date_str = proc.get("date")
        if not date_str:
            continue
        proc_date = datetime.date.fromisoformat(date_str)
        reminders.append(
            _reminder(
                "procedure_prep",
                proc_date + datetime.timedelta(days=_PROC_PREP_DAYS),
                channel="sms",
                subject="Prep for tomorrow's procedure",
                body=f"Your {name} is scheduled for {date_str}. Please review your prep instructions.",
                as_of=today,
            )
        )
        reminders.append(
            _reminder(
                "procedure_results",
                proc_date + datetime.timedelta(days=_PROC_RESULTS_DAYS),
                channel="email",
                subject="Following up on your procedure results",
                body=f"It's been about ten days since your {name}. Let's make sure you have your results and next steps.",
                as_of=today,
            )
        )

    return reminders
