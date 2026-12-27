"""Persistence evidence must come from the updated profile, even after Wi-Fi polling."""
from contextlib import nullcontext
from copy import deepcopy
from unittest.mock import Mock

import pytest

from tests.e2e.user_update import test_user_update as update


def runtime(build, root):
    return dict(fstype='btrfs', uuid='disk', fsroot='/clone', boot_id='boot-' + build,
                profile=dict(release={'BUILD_ID': build}, subvolume=root,
                             hostname='device', machine_id='a' * 32),
                hostname='device', running_hostname='device', kernel='kernel',
                ssh_active='active', ssh_invocation='b' * 32, default_target='desktop',
                default_target_active='active', failed_units='', system_running='running',
                origin_sentinel=None)


@pytest.fixture
def scenario():
    source = dict(name='clone', subvolume={'UUID': 'old'})
    target = dict(name='clone', build='2', subvolume={'UUID': 'new', 'Parent UUID': 'stock'})
    started = runtime('1', source['subvolume'])
    booted = runtime('2', target['subvolume'])
    baseline = dict(runtime=started, home_sha256='c' * 64, config={'setting': 'retained'},
                    desktop_single_click='true', connections={'network': 'digest'},
                    saved_connection_uuid='saved', active_wifi=['wifi'])
    stock = '@stock-snapshots/' + update.Profile.DESKTOP.stock_name('2')
    original = dict(**source, runtime=started, filesystem_uuid='disk', stock_release={'BUILD_ID': '1'},
                    stock_kernels=['kernel'], stock_default_target='desktop',
                    guard={}, catalog={}, entries=[], update_guard={})
    case = Mock()
    case.original = original
    case.create.return_value = source
    case.boot.side_effect = [started, booted]
    case.snapshot.return_value = {'observation': baseline}
    case.update.return_value = dict(command={'returncode': 0}, target=target,
                                    stock=dict(build='2', kernels=['kernel'], default_target='desktop'),
                                    observation={'catalog': {stock: {'uuid': 'stock'}}})
    case.observe.return_value = dict(baseline, runtime=deepcopy(booted))
    case.restored = dict(original, home_fixture_removed=True, desktop_restored=True)
    return case


def run(scenario, reporting):
    update.TestUserUpdate().test_release_update_boot_and_persistence(
        None, lambda source, target: nullcontext(scenario), ('1', '2'), reporting, lambda: None)


def test_retained_data_on_updated_profile(scenario, reporting):
    run(scenario, reporting)


@pytest.mark.parametrize('mismatch', ['source', 'build', 'subvolume', 'root', 'home'])
def test_reject_unrelated_persistence_evidence(scenario, reporting, mismatch):
    observed = scenario.observe.return_value
    if mismatch == 'source':
        observed['runtime'] = scenario.original['runtime']
    elif mismatch == 'build':
        observed['runtime']['profile']['release']['BUILD_ID'] = '1'
    elif mismatch == 'subvolume':
        observed['runtime']['profile']['subvolume']['UUID'] = 'other'
    elif mismatch == 'root':
        observed['runtime']['fsroot'] = '/other'
    else:
        observed['home_sha256'] = 'd' * 64
    with pytest.raises(AssertionError):
        run(scenario, reporting)
    scenario.observe.assert_called_once_with(expected_wifi=['wifi'])
