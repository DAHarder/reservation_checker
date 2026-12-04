from datetime import date

import utils.get_dates as gd


def test_window_runs_one_year_from_start():
    dates = gd.get_future_fridays_and_saturdays(date(2026, 12, 4))
    assert dates[0] == '2027-05-01'
    assert dates[-1] == '2027-09-25'
    assert len(dates) == 43


def test_window_spans_two_calendar_years():
    dates = gd.get_future_fridays_and_saturdays(date(2026, 7, 10))
    assert dates[0] == '2026-07-10'
    assert dates[-1] == '2027-07-10'
    assert any(d.startswith('2026-') for d in dates) and any(d.startswith('2027-') for d in dates)


def test_only_weekend_days_in_camping_months():
    for day in gd.get_future_fridays_and_saturdays(date(2026, 1, 1)):
        parsed = date.fromisoformat(day)
        assert parsed.weekday() in gd.WEEKEND_DAYS
        assert parsed.month in gd.CAMPING_MONTHS


def test_leap_day_start_does_not_crash():
    assert gd.get_future_fridays_and_saturdays(date(2028, 2, 29))


def test_collapse_consecutive_dates():
    dates = ['2027-05-28', '2027-05-21', '2027-05-22', '2027-05-29', '2027-06-04']
    assert gd.collapse_consecutive_dates(dates) == [
        ('2027-05-21', '2027-05-22'),
        ('2027-05-28', '2027-05-29'),
        ('2027-06-04', '2027-06-04'),
    ]


def test_collapse_empty():
    assert gd.collapse_consecutive_dates([]) == []
