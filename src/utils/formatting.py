"""Formatting helpers for availability output."""

RECREATION_GOV_BASE = "https://www.recreation.gov/camping"


def campground_link(campground_id: object) -> str:
    """Recreation.gov page for a campground."""
    return f"{RECREATION_GOV_BASE}/campgrounds/{campground_id}"
