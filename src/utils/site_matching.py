"""Helpers for matching configured site names against Recreation.gov site names.

Recreation.gov site names are inconsistent: '008', '08 Double', '21 Double ' (note
the trailing space), '38 Double Campsite'. A configured entry matches a site if:

* the two are equal after normalization (case, whitespace, leading zeros), or
* the configured entry is just a number (e.g. '21') and the site name starts with
  that number as a whole word ('21 Double' matches; '210' and '21A' do not).
"""

import re
from typing import Iterable, List, Optional, Tuple

_LEADING_NUMBER = re.compile(r"^\s*(\d+)(?=\s|$)")


def normalize_site(name: object) -> str:
    """Normalize a site name for comparison.

    Collapses whitespace, ignores case and removes leading zeros.
    """
    collapsed = " ".join(str(name).split()).casefold()
    stripped = collapsed.lstrip("0")
    return stripped or ("0" if collapsed else "")


def leading_number(name: object) -> Optional[int]:
    """Return the site number a name starts with, e.g. '08 Double' -> 8."""
    match = _LEADING_NUMBER.match(str(name))
    return int(match.group(1)) if match else None


def site_matches(configured: object, actual: object) -> bool:
    """Return True if a configured site entry matches a site name from the API."""
    if normalize_site(configured) == normalize_site(actual):
        return True

    configured_text = str(configured).strip()
    if configured_text.isdigit():
        number = leading_number(actual)
        return number is not None and number == int(configured_text)
    return False


def find_unmatched(configured_sites: Iterable[object], actual_names: Iterable[str]) -> List[str]:
    """Return configured entries that match none of the given site names."""
    actual = list(actual_names)
    return [str(c) for c in configured_sites if not any(site_matches(c, a) for a in actual)]


def sort_key(name: str) -> Tuple[int, int, str]:
    """Sort numbered sites numerically first, then everything else by name."""
    number = leading_number(name)
    if number is not None:
        return (0, number, name.casefold())
    return (1, 0, name.casefold())
