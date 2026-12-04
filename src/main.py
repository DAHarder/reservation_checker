"""Main entry point for the reservation checker application."""

import argparse
import os
from pathlib import Path

import services.availability_service as availability_service
import utils.api_utils as api_utils
import utils.logger as logger_utils

DEFAULT_CONFIG = Path(__file__).resolve().parent / 'config' / 'settings.yaml'


def main() -> None:
    """Parse arguments and check campground availability."""
    # Setup logging
    logger = logger_utils.setup_logger()

    parser = argparse.ArgumentParser(description='Check campground availability for weekends')
    parser.add_argument('--config', type=str, default=str(DEFAULT_CONFIG),
                        help='Path to configuration file (default: src/config/settings.yaml)')
    parser.add_argument('-c', '--campground', action='append', metavar='ID',
                        help='Only check this campground ID from the config (repeatable)')
    parser.add_argument('--only-available', action='store_true',
                        help='Hide months and campgrounds with no availability')
    parser.add_argument('--no-color', action='store_true',
                        help='Disable colored output')
    parser.add_argument('--insecure', action='store_true',
                        help='Skip TLS certificate verification '
                             '(for networks that intercept TLS with an untrusted certificate)')

    args = parser.parse_args()

    if args.no_color:
        os.environ['NO_COLOR'] = '1'  # termcolor honors this on every call
    api_utils.configure(verify_ssl=not args.insecure)

    logger.info("Starting availability check for the next 12 months")

    availability_service.check_availability(
        args.config,
        campground_ids=args.campground,
        only_available=args.only_available,
    )


if __name__ == "__main__":
    main()
