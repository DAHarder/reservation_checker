import utils.site_matching as sm


def test_exact_and_leading_zeros():
    assert sm.site_matches('008', '8')
    assert sm.site_matches('8', '008')
    assert sm.site_matches('08 Double', '08 Double')


def test_ignores_whitespace_and_case():
    assert sm.site_matches('21 Double', '21 Double ')
    assert sm.site_matches('21  double', '21 Double')


def test_number_matches_named_site():
    assert sm.site_matches('21', '21 Double ')
    assert sm.site_matches('038', '38 Double Campsite')
    assert sm.site_matches(38, '38 Double Campsite')  # YAML may parse bare numbers as ints


def test_number_does_not_match_other_numbers_or_suffixes():
    assert not sm.site_matches('2', '21 Double')
    assert not sm.site_matches('21', '210')
    assert not sm.site_matches('2', '2A')
    assert not sm.site_matches('21', 'Loop 21')


def test_named_entry_requires_full_match():
    assert not sm.site_matches('08 Double', '08')
    assert not sm.site_matches('08 Double', '09 Double')


def test_find_unmatched():
    actual = ['07', '08 Double', '21 Double ']
    assert sm.find_unmatched(['07', '21', '28', '99 Double'], actual) == ['28', '99 Double']


def test_sort_key_orders_numbers_first_then_names():
    names = ['Group A', '10', '2 Double', '009', '9']
    assert sorted(names, key=sm.sort_key) == ['2 Double', '009', '9', '10', 'Group A']
