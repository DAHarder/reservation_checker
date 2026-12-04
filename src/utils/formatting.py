"""Formatting helpers for availability output."""

from datetime import date, datetime

RECREATION_GOV_BASE = "https://www.recreation.gov/camping"


def _parse(day: str) -> date:
    return datetime.strptime(day, "%Y-%m-%d").date()


def _short(day: date) -> str:
    return f"{day.strftime('%a')} {day.month}/{day.day}"


def format_date_range(start: str, end: str) -> str:
    """Format a run of consecutive available dates, e.g. 'Fri 5/21 – Sat 5/22 (2 nights)'.

    Args:
        start: First available date (YYYY-MM-DD)
        end: Last available date (YYYY-MM-DD), inclusive. Each date is one night.
    """
    first, last = _parse(start), _parse(end)
    nights = (last - first).days + 1
    label = _short(first) if nights == 1 else f"{_short(first)} – {_short(last)}"
    return f"{label} ({nights} night{'s' if nights != 1 else ''})"


def campground_link(campground_id: object) -> str:
    """Recreation.gov page for a campground."""
    return f"{RECREATION_GOV_BASE}/campgrounds/{campground_id}"
