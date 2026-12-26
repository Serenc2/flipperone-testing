"""A valid payload alone does not show that its DHCP lease stayed bound."""
import pytest

from tests.linux.networking.wifi import test_connectivity as wifi


@pytest.fixture
def transfer():
    nonce = '0123456789abcdef0123456789abcdef'
    address = '192.0.2.5'
    upload, download = wifi.reference_digests(nonce)
    common = dict(status='passed', nonce=nonce, upload_bytes=wifi.PAYLOAD_BYTES,
                  download_bytes=wifi.PAYLOAD_BYTES, upload_sha256=upload, download_sha256=download)
    lease = {'.id': '*1', 'address': address, 'mac-address': '02:00:00:00:00:01', 'status': 'bound'}
    client = dict(common, address=address, lease_before=lease, lease_after=lease.copy())
    return dict(nonce=nonce, address=address, server=common.copy(), client=client)


def test_same_bound_lease_is_accepted(transfer, reporting):
    wifi.assert_wifi_transfer(transfer, reporting)


@pytest.mark.parametrize('lease', [None, {}, '192.0.2.5'])
def test_matching_missing_lease_evidence_is_rejected(transfer, reporting, lease):
    transfer['client'].update(lease_before=lease, lease_after=lease)
    with pytest.raises(AssertionError):
        wifi.assert_wifi_transfer(transfer, reporting)


@pytest.mark.parametrize('field,value', [
    ('address', '192.0.2.9'), ('status', 'waiting'), ('mac-address', ''), ('.id', None),
])
def test_matching_invalid_leases_are_rejected(transfer, reporting, field, value):
    for phase in ('lease_before', 'lease_after'):
        transfer['client'][phase][field] = value
    with pytest.raises(AssertionError):
        wifi.assert_wifi_transfer(transfer, reporting)


def test_different_bound_lease_is_rejected(transfer, reporting):
    transfer['client']['lease_after']['.id'] = '*2'
    with pytest.raises(AssertionError):
        wifi.assert_wifi_transfer(transfer, reporting)
