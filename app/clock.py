# Copyright 2026 CareConductor.
#
# SimulatedClock — an injectable "today" so follow-up scheduling is deterministic
# and unit-testable. Real wall-clock time makes reminder-date assertions flaky;
# a fixed clock lets a test advance "today" and assert that the set of reminders
# that fire changes accordingly.

from __future__ import annotations

import datetime


class SimulatedClock:
    """A deterministic clock the follow-up scheduler reads instead of the OS clock.

    Construct with a fixed date (``SimulatedClock(today=date(2026, 7, 6))``) or with
    an ISO string (``SimulatedClock.from_iso("2026-07-06")``). ``advance(days=N)``
    moves the simulated day forward, which is how tests prove that reminders are
    date-driven rather than fired unconditionally.
    """

    def __init__(self, today: datetime.date | None = None) -> None:
        # Default to the project's reference date so demo output is reproducible
        # regardless of when the code actually runs.
        self._today = today or datetime.date(2026, 7, 6)

    @classmethod
    def from_iso(cls, iso_date: str) -> "SimulatedClock":
        """Build a clock from an ISO-8601 date string, e.g. ``"2026-07-06"``."""
        return cls(datetime.date.fromisoformat(iso_date))

    def today(self) -> datetime.date:
        """Return the current simulated date."""
        return self._today

    def today_iso(self) -> str:
        """Return the current simulated date as an ISO-8601 string."""
        return self._today.isoformat()

    def plus_days(self, days: int) -> datetime.date:
        """Return the date ``days`` after today without mutating the clock."""
        return self._today + datetime.timedelta(days=days)

    def advance(self, days: int) -> datetime.date:
        """Move the simulated clock forward by ``days`` and return the new today."""
        self._today = self._today + datetime.timedelta(days=days)
        return self._today
