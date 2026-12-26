"""Product acceptance of iperf3 measurements."""
from math import isfinite


def _measurement(summary, field):
    value = summary.get(field)
    # JSON booleans compare like integers, and large exponents can decode to infinity.
    assert type(value) is int or (type(value) is float and isfinite(value)), (field, value)
    return value


def check_iperf(data, minimum_seconds=59):
    assert not data.get('error'), data
    for side in ('sum_sent', 'sum_received'):
        result = data.get('end', {}).get(side, {})
        assert _measurement(result, 'bytes') > 0 and _measurement(result, 'bits_per_second') > 0, data
        if minimum_seconds is not None:
            assert _measurement(result, 'seconds') >= minimum_seconds, 'Incomplete measurement interval: ' + str(data)
