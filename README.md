# Campground Availability Checker

A Python tool that checks campsite availability on weekends (Fridays and Saturdays) for camping months (May–September) over the next 12 months using the Recreation.gov API.

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create your configuration:
   ```bash
   cp src/config/settings.yaml.template src/config/settings.yaml
   ```

3. Edit `src/config/settings.yaml` with your desired campgrounds and sites

4. Run the checker:
   ```bash
   python src/main.py
   ```

## Configuration

Create `src/config/settings.yaml` with your campground details:

```yaml
campgrounds:
- id: 232868
  sites: 
  - '008'
  - '016'
  - '041'
```

Site entries match Recreation.gov site names ignoring case, extra whitespace and leading zeros.
A bare number also matches a site that *starts with* that number, so `'21'` matches `'21 Double'`
(but not `'210'` or `'21A'`). If a configured site matches nothing at a campground, the output
warns you.

## Flag Options

- `--config PATH` - Use a different config file (default: `src/config/settings.yaml`)
- `-c, --campground ID` - Only check this campground from the config (repeatable)
- `--only-available` - Hide months and campgrounds with no availability
- `--no-color` - Disable colored output
- `--insecure` - Skip TLS certificate verification. Only needed on networks that intercept TLS
  with a certificate your machine doesn't trust; the alternative is to point `REQUESTS_CA_BUNDLE`
  at your CA bundle.

## Output

Availability is grouped by site, with consecutive nights collapsed. Each campground is
preceded by its Recreation.gov booking link:

```
May 2027:
  38 Double Campsite
      Fri 5/21 – Sat 5/22 (2 nights)
      Fri 5/28 – Sat 5/29 (2 nights)
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
```
