"""Acceptance of observed addresses, carrier and routes on a reserved data link."""
import pytest

from tests.linux.networking.links.test_functional_links import assert_data_path


@pytest.fixture
def data_link():
    return {
        'interface': 'flipusb0', 'address': '192.0.2.2',
        'addresses': ['192.0.2.3', '192.0.2.2'], 'carrier': '1',
        'routes': [{'dev': 'flipusb0'}], 'route_device': 'flipusb0',
    }


def test_data_path_allows_a_secondary_reserved_address(data_link, reporting):
    assert_data_path(data_link, reporting)


@pytest.mark.parametrize('change', [
    pytest.param({'addresses': ['192.0.2.3']}, id='reserved-address-missing'),
    pytest.param({'carrier': '0'}, id='carrier-down'),
    pytest.param({'routes': [{'dev': 'management0'}], 'route_device': 'management0'},
                 id='management-route'),
    pytest.param({'routes': [{}], 'route_device': None}, id='route-without-device'),
    # Leave the derived device intact to test route cardinality independently.
    pytest.param({'routes': []}, id='missing-route'),
    pytest.param({'routes': [{'dev': 'flipusb0'}, {'dev': 'management0'}]}, id='ambiguous-route'),
])
def test_data_path_rejects_invalid_observations(data_link, change, reporting):
    with pytest.raises(AssertionError):
        assert_data_path({**data_link, **change}, reporting)
