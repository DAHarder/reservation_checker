import utils.formatting as fmt


def test_format_two_night_range():
    assert fmt.format_date_range('2027-05-21', '2027-05-22') == 'Fri 5/21 – Sat 5/22 (2 nights)'


def test_format_single_night():
    assert fmt.format_date_range('2027-06-04', '2027-06-04') == 'Fri 6/4 (1 night)'
