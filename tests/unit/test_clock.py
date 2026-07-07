# Unit tests for the SimulatedClock. Pure, deterministic, no LLM/network.

import datetime

from app.clock import SimulatedClock


def test_default_today_is_reference_date():
    assert SimulatedClock().today() == datetime.date(2026, 7, 6)


def test_from_iso_and_today_iso():
    clock = SimulatedClock.from_iso("2026-01-15")
    assert clock.today() == datetime.date(2026, 1, 15)
    assert clock.today_iso() == "2026-01-15"


def test_plus_days_does_not_mutate():
    clock = SimulatedClock.from_iso("2026-07-06")
    assert clock.plus_days(7) == datetime.date(2026, 7, 13)
    # plus_days is a pure query — today must be unchanged.
    assert clock.today() == datetime.date(2026, 7, 6)


def test_advance_mutates_and_returns_new_today():
    clock = SimulatedClock.from_iso("2026-07-06")
    assert clock.advance(3) == datetime.date(2026, 7, 9)
    assert clock.today() == datetime.date(2026, 7, 9)
