"""API utilities for interacting with recreation.gov."""

import logging
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urlencode

import requests
import urllib3
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Constants
RECREATION_GOV_API_BASE = "https://www.recreation.gov/api/camps"
API_TIMEOUT = 30
USER_AGENT = "Mozilla/5.0"
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 0.5
RETRY_STATUS_CODES = (429, 500, 502, 503, 504)
SSL_HINT = (
    "SSL certificate verification failed. If you are behind a TLS-intercepting proxy, "
    "set REQUESTS_CA_BUNDLE to your CA bundle or re-run with --insecure."
)

# Cache for campground names to avoid repeated API calls
_campground_name_cache: Dict[str, str] = {}

_verify_ssl = True

logger = logging.getLogger("reservation_checker")


class SSLVerificationError(Exception):
    """Raised when the TLS certificate for recreation.gov cannot be verified."""


def _build_session() -> requests.Session:
    """Create a session that retries transient failures with exponential backoff."""
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=RETRY_BACKOFF_SECONDS,
        status_forcelist=RETRY_STATUS_CODES,
        allowed_methods=("GET",),
        raise_on_status=False,  # hand the final response back so callers can log the status
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=16))
    session.headers.update({"User-Agent": USER_AGENT})
    return session


_session = _build_session()


def configure(verify_ssl: bool = True) -> None:
    """Configure API behavior.

    Args:
        verify_ssl: Verify TLS certificates. Disable only on networks that
            intercept TLS with a certificate your machine does not trust.
    """
    global _verify_ssl
    _verify_ssl = verify_ssl
    if not verify_ssl:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def fetch_campground_name(campground_id: str) -> str:
    """Fetch the campground name from recreation.gov API with caching.

    Args:
        campground_id: The campground ID to fetch the name for

    Returns:
        The campground name or a fallback string if not found

    Raises:
        SSLVerificationError: If the TLS certificate cannot be verified
    """
    # Check cache first
    if campground_id in _campground_name_cache:
        logger.debug(f"Using cached name for campground {campground_id}")
        return _campground_name_cache[campground_id]

    api_url = f"{RECREATION_GOV_API_BASE}/campgrounds/{campground_id}"

    try:
        response = _session.get(api_url, timeout=API_TIMEOUT, verify=_verify_ssl)

        if response.status_code == 200:
            data = response.json()
            name = data["campground"]["facility_name"]
            logger.debug(f"Fetched name for campground {campground_id}: {name}")
        elif response.status_code == 404:
            name = f"Campground {campground_id} (name not found)"
            logger.warning(f"Campground {campground_id} not found (404)")
        else:
            name = f"Campground {campground_id} (error fetching name)"
            logger.error(f"Error fetching name for {campground_id}: status {response.status_code}")

    except requests.exceptions.SSLError as e:
        logger.warning(f"SSL error fetching name for {campground_id}: {e}")  # file only; the CLI prints SSL_HINT once
        raise SSLVerificationError(SSL_HINT) from e
    except requests.exceptions.RequestException as e:
        name = f"Campground {campground_id} (network error)"
        logger.error(f"Network error fetching name for {campground_id}: {e}")
    except Exception as e:
        name = f"Campground {campground_id} (unexpected error)"
        logger.error(f"Unexpected error fetching name for {campground_id}: {e}")

    _campground_name_cache[campground_id] = name
    return name


def fetch_campground_data(campground_id: str, month: int, year: int) -> Optional[List[Dict]]:
    """Fetch availability data for a campground for a specific month.

    Args:
        campground_id: The campground ID
        month: Month number (1-12)
        year: Year (e.g., 2025)

    Returns:
        List of availability data dictionaries (possibly empty), or None if the
        request failed. Failures are logged, not printed.

    Raises:
        SSLVerificationError: If the TLS certificate cannot be verified
    """
    # Format the date to the first day of the month
    date = datetime(year, month, 1).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    params = {"start_date": date}

    api_url = f"{RECREATION_GOV_API_BASE}/availability/campground/{campground_id}/month?{urlencode(params)}"

    logger.debug(f"Fetching data for campground {campground_id}, month {month}/{year}")

    try:
        response = _session.get(api_url, timeout=API_TIMEOUT, verify=_verify_ssl)

        if response.status_code == 200:
            data = response.json()
            results = []

            # Iterate over each campsite
            for campsite in data["campsites"].values():
                results.append({
                    "campsite_id": campsite["campsite_id"],
                    "site": campsite["site"],
                    "quantities": campsite["quantities"],
                    "availabilities": campsite.get("availabilities", {}),
                })

            logger.debug(f"Successfully fetched {len(results)} campsites for {campground_id}")
            return results
        elif response.status_code == 400:
            logger.error(f"Invalid request for campground {campground_id} (month {month}/{year}). "
                         "Check if campground ID is valid.")
        elif response.status_code == 404:
            logger.error(f"Campground {campground_id} not found.")
        else:
            logger.error(f"Failed to get data for campground {campground_id} "
                         f"(month {month}/{year}). Status code: {response.status_code}")
        return None

    except requests.exceptions.SSLError as e:
        logger.warning(f"SSL error fetching data for campground {campground_id}: {e}")
        raise SSLVerificationError(SSL_HINT) from e
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error fetching data for campground {campground_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching data for campground {campground_id}: {e}", exc_info=True)
        return None
