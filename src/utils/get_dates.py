"""Utilities for getting camping dates."""

import logging
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple

# Constants
CAMPING_MONTHS = [5, 6, 7, 8, 9]  # May through September
WEEKEND_DAYS = [4, 5]  # Friday (4) and Saturday (5)

logger = logging.getLogger("reservation_checker")


def _add_one_year(start: date) -> date:
    """Return the date one year after start (Feb 29 maps to Feb 28)."""
    try:
        return start.replace(year=start.year + 1)
    except ValueError:
        return start.replace(year=start.year + 1, day=28)


def get_future_fridays_and_saturdays(from_date: Optional[date] = None) -> List[str]:
    """Get camping-season Fridays and Saturdays within one year of from_date.

    Args:
        from_date: First day of the window. Defaults to today.

    Returns:
        List of date strings in YYYY-MM-DD format, from from_date through
        one year later (inclusive), limited to CAMPING_MONTHS.
    """
    start = from_date or date.today()
    end = _add_one_year(start)

    days = []
    current = start
    while current <= end:
        if current.weekday() in WEEKEND_DAYS and current.month in CAMPING_MONTHS:
            days.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    logger.info(f"Found {len(days)} weekend dates from {start} to {end}")
    return days


def collapse_consecutive_dates(dates: List[str]) -> List[Tuple[str, str]]:
    """Collapse YYYY-MM-DD strings into (first, last) runs of consecutive days.

    Example: ['2027-05-21', '2027-05-22', '2027-05-28'] ->
             [('2027-05-21', '2027-05-22'), ('2027-05-28', '2027-05-28')]
    """
    runs: List[Tuple[str, str]] = []
    previous: Optional[date] = None
    run_start = ""
    for day in sorted(dates):
        current = datetime.strptime(day, "%Y-%m-%d").date()
        if previous is not None and current - previous == timedelta(days=1):
            runs[-1] = (run_start, day)
        else:
            run_start = day
            runs.append((day, day))
        previous = current
    return runs
