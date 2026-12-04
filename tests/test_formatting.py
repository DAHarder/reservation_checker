import utils.formatting as fmt


def test_campground_link():
    assert fmt.campground_link(250032) == 'https://www.recreation.gov/camping/campgrounds/250032'
