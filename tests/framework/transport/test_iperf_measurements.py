"""Check both endpoints of an iperf3 run using parsed JSON values."""
import json

import pytest

from tests.linux.networking.ethernet.assertions import check_iperf


@pytest.fixture
def measurement():
    return {'end': {side: {'bytes': 8192, 'bits_per_second': 1110.78, 'seconds': 59}
                    for side in ('sum_sent', 'sum_received')}}


def test_minimum_duration_is_inclusive(measurement):
    check_iperf(measurement)


@pytest.mark.parametrize('side', ['sum_sent', 'sum_received'])
@pytest.mark.parametrize('field,raw', [
    ('bytes', 'true'), ('bits_per_second', 'true'),
    ('bytes', '1e999'), ('bits_per_second', '1e999'), ('seconds', '1e999'),
    ('bytes', '0'), ('bits_per_second', '0'), ('seconds', '58.999'),
    ('bytes', 'null'), ('bits_per_second', '"fast"'), ('seconds', 'null'),
])
def test_invalid_iperf_summary_fails(measurement, side, field, raw):
    measurement['end'][side][field] = json.loads(raw)
    with pytest.raises(AssertionError):
        check_iperf(measurement)


def test_optional_duration_does_not_disable_traffic_checks(measurement):
    for result in measurement['end'].values():
        del result['seconds']
    check_iperf(measurement, minimum_seconds=None)
    measurement['end']['sum_received']['bytes'] = True
    with pytest.raises(AssertionError):
        check_iperf(measurement, minimum_seconds=None)
