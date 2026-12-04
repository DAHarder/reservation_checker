"""Business logic for checking campground availability."""

import calendar
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml
from termcolor import colored

import utils.api_utils as api_utils
import utils.config_validator as config_validator
import utils.formatting as formatting
import utils.get_dates as get_dates
import utils.site_matching as site_matching

# Constants
MAX_WORKERS = 6  # Concurrent API requests

logger = logging.getLogger("reservation_checker")

MonthKey = Tuple[int, int]  # (year, month)


@dataclass
class SiteAvailability:
    """Available dates for one campsite in one month."""
    site: str
    campsite_id: str
    dates: List[str]


@dataclass
class MonthResult:
    """Availability of the configured sites at one campground for one month."""
    year: int
    month: int
    fetch_failed: bool = False
    has_nyr: bool = False  # Some dates are Not Yet Released
    available: List[SiteAvailability] = field(default_factory=list)
    site_names: List[str] = field(default_factory=list)  # Every site the API returned

    @property
    def label(self) -> str:
        return f"{calendar.month_name[self.month]} {self.year}"


def load_settings(config_path: str) -> Optional[Dict[str, Any]]:
    """Load and validate the settings file, printing an error and returning None on failure."""
    try:
        with open(config_path, 'r') as file:
            settings = yaml.safe_load(file)

        config_validator.validate_settings(settings)
        logger.info(f"Configuration loaded from {config_path}")
        return settings

    except FileNotFoundError:
        error_msg = f"Error: {config_path} not found. Please copy settings.yaml.template to settings.yaml and configure it."
    except yaml.YAMLError as e:
        error_msg = f"Error reading {config_path}: {e}"
    except ValueError as e:
        error_msg = f"Configuration error: {e}"

    logger.error(error_msg)
    print(colored(error_msg, 'red'))
    return None


def group_dates_by_month(dates: List[str]) -> Dict[MonthKey, List[str]]:
    """Group YYYY-MM-DD strings by (year, month); a one-year window can span two years."""
    grouped: Dict[MonthKey, List[str]] = defaultdict(list)
    for date in dates:
        date_obj = datetime.strptime(date, "%Y-%m-%d")
        grouped[(date_obj.year, date_obj.month)].append(date)
    return dict(grouped)


def analyze_month(results: Optional[List[Dict]], configured_sites: Sequence[Any],
                  dates: List[str], year: int, month: int) -> MonthResult:
    """Work out which configured sites are available on the given dates.

    Args:
        results: Campsite data from the API for the month, or None if the fetch failed
        configured_sites: Site entries from the config
        dates: The weekend dates (YYYY-MM-DD) to look at in this month
        year: Year of the month
        month: Month number
    """
    month_result = MonthResult(year=year, month=month)
    if results is None:
        month_result.fetch_failed = True
        return month_result

    for result in results:
        site = result['site'].strip()
        month_result.site_names.append(site)

        if not any(site_matching.site_matches(configured, site) for configured in configured_sites):
            continue

        available_dates = []
        for date in dates:
            availability_status = result['availabilities'].get(date + "T00:00:00Z")

            # Only "Available" counts. This filters out "NYR" (Not Yet Released), "Reserved", etc.
            if availability_status == "Available":
                available_dates.append(date)
            elif availability_status == "NYR":
                month_result.has_nyr = True

        if available_dates:
            month_result.available.append(
                SiteAvailability(site=site, campsite_id=result['campsite_id'], dates=available_dates))

    return month_result


def _fetch_all(campgrounds: List[Dict], months: List[MonthKey]) -> Tuple[Dict, Dict]:
    """Fetch campground names and monthly availability concurrently.

    Returns:
        (names keyed by campground id, raw API results keyed by (id, year, month))

    Raises:
        api_utils.SSLVerificationError: If TLS verification fails
    """
    executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    try:
        name_futures = {
            c['id']: executor.submit(api_utils.fetch_campground_name, c['id'])
            for c in campgrounds
        }
        data_futures = {
            (c['id'], year, month): executor.submit(api_utils.fetch_campground_data, c['id'], month, year)
            for c in campgrounds
            for (year, month) in months
        }
        names = {cid: future.result() for cid, future in name_futures.items()}
        data = {key: future.result() for key, future in data_futures.items()}
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
    return names, data


def _print_campground(campground: Dict, name: str, month_results: List[MonthResult],
                      only_available: bool) -> None:
    """Print the results for one campground."""
    campground_id = campground['id']

    fetched = [r for r in month_results if not r.fetch_failed]
    all_site_names = [n for r in fetched for n in r.site_names]
    # Only warn when we actually saw the campground's sites; otherwise every entry looks unmatched
    unmatched = site_matching.find_unmatched(campground['sites'], all_site_names) if fetched else []
    has_failures = len(fetched) != len(month_results)
    has_availability = any(r.available for r in month_results)

    if only_available and not (has_availability or unmatched or has_failures):
        return

    print(f"Checking data for {name} (ID: {campground_id})")
    print(colored(formatting.campground_link(campground_id), 'yellow'))

    if unmatched:
        sites = ", ".join(repr(s) for s in unmatched)
        msg = f"⚠ Configured site(s) not found at this campground: {sites}"
        logger.warning(f"{campground_id}: {msg}")
        print(colored(msg, 'yellow'))

    for month_result in month_results:
        if month_result.fetch_failed:
            print(colored(f"⚠ Could not fetch data for {month_result.label} (see logs)", 'yellow'))
        elif month_result.available:
            print(f"\n{month_result.label}:")
            for entry in sorted(month_result.available, key=lambda e: site_matching.sort_key(e.site)):
                logger.info(f"Available: {campground_id} - {entry.site} - {', '.join(entry.dates)}")
                print(colored(f"  {entry.site}", 'green'))
                for start, end in get_dates.collapse_consecutive_dates(entry.dates):
                    print(f"      {formatting.format_date_range(start, end)}")
        elif not only_available:
            if month_result.has_nyr:
                print(colored(f"✗ No campsites available for {month_result.label} (some dates not yet released)", 'red'))
            else:
                print(colored(f"✗ No campsites found for {month_result.label}", 'red'))
    print("-" * 50)  # Separator for each campground


def check_availability(config_path: str = 'config/settings.yaml',
                       campground_ids: Optional[Sequence[str]] = None,
                       only_available: bool = False) -> None:
    """Check campground availability for the next 12 months.

    Args:
        config_path: Path to the settings YAML file
        campground_ids: If given, only check these campground IDs from the config
        only_available: Hide months and campgrounds with no availability
    """
    settings = load_settings(config_path)
    if settings is None:
        return

    campgrounds = settings['campgrounds']
    if campground_ids:
        wanted = {str(cid) for cid in campground_ids}
        campgrounds = [c for c in campgrounds if str(c['id']) in wanted]
        for missing in sorted(wanted - {str(c['id']) for c in campgrounds}):
            msg = f"Campground {missing} is not in {config_path}; skipping."
            logger.warning(msg)
            print(colored(msg, 'yellow'))
        if not campgrounds:
            return

    # Get all camping-season Fridays and Saturdays from today through one year out
    all_dates = get_dates.get_future_fridays_and_saturdays()
    dates_by_month = group_dates_by_month(all_dates)
    logger.info(f"Found {len(all_dates)} weekend dates to check")

    try:
        names, raw_results = _fetch_all(campgrounds, list(dates_by_month))
    except api_utils.SSLVerificationError as e:
        print(colored(str(e), 'red'))
        return

    print("")
    for campground in campgrounds:
        campground_id = campground['id']
        logger.info(f"Checking campground ID: {campground_id}")
        month_results = [
            analyze_month(raw_results[(campground_id, year, month)], campground['sites'], dates, year, month)
            for (year, month), dates in dates_by_month.items()
        ]
        _print_campground(campground, names[campground_id], month_results, only_available)

    logger.info("Availability check completed")
    print(colored("Availability check completed.", 'blue'))
    print("")
