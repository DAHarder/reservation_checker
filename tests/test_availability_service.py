import pytest

import services.availability_service as svc
import utils.api_utils as api_utils


def campsite(site, availabilities, campsite_id='1'):
    return {'campsite_id': campsite_id, 'site': site, 'quantities': {}, 'availabilities': availabilities}


DATES = ['2027-05-21', '2027-05-22', '2027-05-28']


def test_analyze_month_matches_by_number_and_strips_names():
    results = [
        campsite('21 Double ', {'2027-05-21T00:00:00Z': 'Available', '2027-05-22T00:00:00Z': 'Available',
                                '2027-05-28T00:00:00Z': 'Reserved'}, campsite_id='89746'),
        campsite('22', {'2027-05-21T00:00:00Z': 'Available'}),
    ]
    month = svc.analyze_month(results, ['21'], DATES, 2027, 5)
    assert [(a.site, a.campsite_id, a.dates) for a in month.available] == [
        ('21 Double', '89746', ['2027-05-21', '2027-05-22'])]
    assert month.site_names == ['21 Double', '22']
    assert not month.has_nyr and not month.fetch_failed


def test_analyze_month_flags_not_yet_released():
    results = [campsite('07', {'2027-05-21T00:00:00Z': 'NYR'})]
    month = svc.analyze_month(results, ['07'], DATES, 2027, 5)
    assert month.has_nyr and not month.available


def test_analyze_month_none_means_fetch_failed():
    month = svc.analyze_month(None, ['07'], DATES, 2027, 5)
    assert month.fetch_failed


def test_group_dates_by_month_spans_years():
    grouped = svc.group_dates_by_month(['2026-09-04', '2027-09-03'])
    assert list(grouped) == [(2026, 9), (2027, 9)]


@pytest.fixture
def one_campground_config(tmp_path):
    path = tmp_path / 'settings.yaml'
    path.write_text("campgrounds:\n- id: 1\n  sites:\n  - '21'\n  - '99'\n")
    return str(path)


def fake_api(monkeypatch, month_data):
    monkeypatch.setattr(svc.get_dates, 'get_future_fridays_and_saturdays', lambda: ['2027-05-21', '2027-05-22'])
    monkeypatch.setattr(api_utils, 'fetch_campground_name', lambda cid: 'Test Campground')
    monkeypatch.setattr(api_utils, 'fetch_campground_data', lambda cid, month, year: month_data)


def test_output_groups_by_site_and_warns_about_unmatched(monkeypatch, capsys, one_campground_config):
    fake_api(monkeypatch, [campsite('21 Double ', {'2027-05-21T00:00:00Z': 'Available',
                                                   '2027-05-22T00:00:00Z': 'Available'}, campsite_id='89746')])
    svc.check_availability(one_campground_config)
    out = capsys.readouterr().out
    assert "Configured site(s) not found at this campground: '99'" in out
    assert 'May 2027:' in out
    assert '✓ Campsite 21 Double is available on 2027-05-21' in out
    assert '✓ Campsite 21 Double is available on 2027-05-22' in out


def test_fetch_failure_is_reported_not_called_empty(monkeypatch, capsys, one_campground_config):
    fake_api(monkeypatch, None)
    svc.check_availability(one_campground_config)
    out = capsys.readouterr().out
    assert 'Could not fetch data for May 2027' in out
    assert 'not found at this campground' not in out  # no data, so no basis for the warning


def test_only_available_hides_empty_campgrounds(monkeypatch, capsys, one_campground_config):
    fake_api(monkeypatch, [campsite('21', {'2027-05-21T00:00:00Z': 'Reserved'}),
                           campsite('99', {'2027-05-21T00:00:00Z': 'Reserved'})])
    svc.check_availability(one_campground_config, only_available=True)
    out = capsys.readouterr().out
    assert 'Test Campground' not in out
    assert 'Availability check completed.' in out


def test_campground_filter(monkeypatch, capsys, one_campground_config):
    fake_api(monkeypatch, [campsite('21', {'2027-05-21T00:00:00Z': 'Available'})])
    svc.check_availability(one_campground_config, campground_ids=['1', '555'])
    out = capsys.readouterr().out
    assert 'Campground 555 is not in' in out
    assert 'Test Campground' in out


def test_ssl_error_prints_once_and_stops(monkeypatch, capsys, one_campground_config):
    fake_api(monkeypatch, [])

    def boom(cid):
        raise api_utils.SSLVerificationError(api_utils.SSL_HINT)
    monkeypatch.setattr(api_utils, 'fetch_campground_name', boom)
    svc.check_availability(one_campground_config)
    out = capsys.readouterr().out
    assert out.count('SSL certificate verification failed') == 1
    assert 'Availability check completed.' not in out


def test_sites_print_in_numeric_order(monkeypatch, capsys, tmp_path):
    config = tmp_path / 'settings.yaml'
    config.write_text("campgrounds:\n- id: 1\n  sites:\n  - '3'\n  - '10'\n  - '21'\n  - '69'\n")
    available = {'2027-05-21T00:00:00Z': 'Available'}
    # API returns them out of order
    fake_api(monkeypatch, [campsite('069', available), campsite('10', available),
                           campsite('21 Double ', available), campsite('003', available)])
    svc.check_availability(str(config))
    lines = [l for l in capsys.readouterr().out.splitlines() if l.startswith('✓')]
    assert [l.split()[2] for l in lines] == ['003', '10', '21', '069']
