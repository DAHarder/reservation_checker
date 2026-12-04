# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python tool that checks campsite availability on Recreation.gov for weekends (Fridays and Saturdays) during the camping season (May through September). The tool queries the Recreation.gov API for configured campgrounds and sites, displaying available dates with colored terminal output.

## Running the Application

```bash
# From the repository root
python src/main.py

# With custom config file
python src/main.py --config path/to/settings.yaml

# Useful flags: -c/--campground ID (repeatable), --only-available, --no-color, --insecure
# Tests
pip install -r requirements-dev.txt && pytest
```

## Setup and Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Create configuration
cp src/config/settings.yaml.template src/config/settings.yaml
# Edit settings.yaml with desired campground IDs and site numbers
```

## Configuration

Configuration is stored in `src/config/settings.yaml` (not version controlled). The template shows the expected format:

```yaml
campgrounds:
- id: 232868          # Recreation.gov campground ID
  sites:
  - '008'             # Site numbers as strings
  - '016'
  - '041'
```

## Architecture

The codebase follows a service-oriented structure:

- **main.py**: Entry point that handles CLI arguments and orchestrates the availability check
- **services/availability_service.py**: Core business logic
  - Fetches all campground names and campground-months concurrently (thread pool)
  - `analyze_month()` (pure) turns API data into per-site available dates; `_print_campground()` renders them
  - Output is grouped by site with consecutive nights collapsed
  - Warns when a configured site matches nothing at the campground
  - Distinguishes API failures (yellow warning) from months with no availability (red)
- **utils/api_utils.py**: Recreation.gov API wrapper
  - Shared `requests` session with retries/backoff on 429/5xx; failures are logged, not printed
  - Fetches campground names (cached) and availability by month
  - TLS is verified by default; `configure(verify_ssl=False)` (CLI `--insecure`) disables it. This machine's network intercepts TLS, so `--insecure` is needed here.
- **utils/get_dates.py**: Date utilities
  - Fridays/Saturdays in camping months (May-September) from today through one year out (rolling window)
  - `collapse_consecutive_dates()` merges runs of consecutive days
- **utils/site_matching.py**: Matches configured sites to API site names (case/whitespace/leading-zero insensitive; a bare number matches a site starting with that number)
- **utils/formatting.py**: Date-range text and the Recreation.gov campground link
- **utils/config_validator.py**: Validates settings.yaml structure
- **utils/logger.py**: Logging setup (errors to console, all logs to daily file in `logs/`)

## Important Constants

- `CAMPING_MONTHS = [5, 6, 7, 8, 9]` / `WEEKEND_DAYS = [4, 5]` (Friday, Saturday): defined once in `utils/get_dates.py`
- API endpoint: `https://www.recreation.gov/api/camps`
- Logs are written to `logs/reservation_checker_YYYYMMDD.log`

## Key Behaviors

- The application checks a rolling window: today through one year later (may span two calendar years)
- API responses include availability quantities as a dictionary keyed by ISO datetime strings (e.g., `"2025-05-16T00:00:00Z": 1`)
- Campground names are cached in-memory to reduce API calls
- Results are displayed per-campground with Recreation.gov URLs for easy booking
- Default config path is `src/config/settings.yaml` regardless of the working directory
