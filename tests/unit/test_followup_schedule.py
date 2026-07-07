# Tests for the follow-up scheduler date-math tool.
# Pure Python, driven by an injected SimulatedClock so reminder dates are
# deterministic. Advancing the clock changes which reminders are already "due",
# proving reminders are date-driven not fired blindly.

from app.clock import SimulatedClock
from app.tools.followup_schedule import compute_followups


def _clock():
    return SimulatedClock.from_iso("2026-07-06")


def test_new_rx_schedules_day7_adherence():
    orders = {"rx": [{"drug": "lisinopril", "type": "new"}]}
    reminders = compute_followups(orders, clock=_clock())
    adherence = [r for r in reminders if r["kind"] == "rx_adherence"]
    assert len(adherence) == 1
    assert adherence[0]["due_date"] == "2026-07-13"  # today + 7
    assert adherence[0]["channel"] in ("email", "sms")


def test_refill_does_not_schedule_adherence():
    # Only *new* starts get the day-7 adherence nudge; a refill is continuation.
    orders = {"rx": [{"drug": "lisinopril", "type": "refill"}]}
    reminders = compute_followups(orders, clock=_clock())
    assert [r for r in reminders if r["kind"] == "rx_adherence"] == []


def test_lab_schedules_day3_results_nudge():
    orders = {"labs": [{"test": "CBC"}]}
    reminders = compute_followups(orders, clock=_clock())
    lab = [r for r in reminders if r["kind"] == "lab_results_nudge"]
    assert len(lab) == 1
    assert lab[0]["due_date"] == "2026-07-09"  # today + 3


def test_biopsy_schedules_prep_and_results():
    orders = {"procs": [{"procedure": "skin biopsy", "date": "2026-07-20"}]}
    reminders = compute_followups(orders, clock=_clock())
    kinds = {r["kind"]: r for r in reminders}
    assert kinds["procedure_prep"]["due_date"] == "2026-07-19"  # procedure date - 1
    assert kinds["procedure_results"]["due_date"] == "2026-07-30"  # procedure date + 10


def test_advancing_clock_marks_reminder_due():
    # Same visit (day-7 adherence anchored to 2026-07-13), checked at two times.
    orders = {"rx": [{"drug": "lisinopril", "type": "new"}]}

    on_visit_day = compute_followups(orders, clock=_clock())
    assert on_visit_day[0]["due_date"] == "2026-07-13"
    assert on_visit_day[0]["is_due"] is False  # day-7 not reached on day 0

    # Advance only the check date; the reminder's due date must NOT move.
    later = compute_followups(orders, clock=_clock(), as_of=SimulatedClock.from_iso("2026-07-14"))
    assert later[0]["due_date"] == "2026-07-13"  # anchored to the visit, unchanged
    assert later[0]["is_due"] is True  # 2026-07-13 <= 2026-07-14


def test_empty_orders_yield_no_reminders():
    assert compute_followups({}, clock=_clock()) == []
