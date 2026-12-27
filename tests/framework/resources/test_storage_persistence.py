"""Host-side checks for the retained UFS reference across a planned reboot."""
from contextlib import nullcontext
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fone_testing.platforms.linux.storage import Storage
from fone_testing.platforms.linux.workloads import STORAGE_REFERENCE, Workloads
from tests.fixtures.workloads import PlannedReboot, UfsWrite
from tests.linux.storage import test_integrity as integrity


def readback(reference):
    return dict(stage='storage-after-reboot', status='pass', boot_id='restarted',
                expected_sha256=reference['sha256'], sha256=reference['sha256'],
                path=reference['path'], filesystem_uuid=reference['filesystem_uuid'],
                filesystem_root=reference['filesystem_root'], inode=reference['inode'])


@pytest.fixture
def persistence():
    reference = dict(path='/fixture/results/' + STORAGE_REFERENCE, boot_id='original', sha256='ab' * 32,
                     size_mib=8, filesystem_uuid='volume-a', filesystem_root='/profile', inode=1234)
    write = UfsWrite(result=dict(exit_code=0, status='pass', reference=reference))
    reboot = PlannedReboot(before=SimpleNamespace(boot_id='original'),
                           after=SimpleNamespace(boot_id='restarted'))
    reporting = SimpleNamespace(step=lambda title: nullcontext())
    storage = Mock(spec=Storage)
    storage.read_after_reboot.return_value = dict(exit_code=0, **readback(reference))
    dut = SimpleNamespace(linux=SimpleNamespace(storage=storage))

    def verify():
        integrity.TestStorageIntegrity().test_ufs_file_persists_after_reboot(write, reboot, reporting, dut)

    return SimpleNamespace(write=write, reboot=reboot, verify=verify, storage=storage, reference=reference)


def test_read_uses_new_boot_and_original_file_identity(persistence):
    case = persistence
    case.verify()
    case.storage.read_after_reboot.assert_called_once_with(case.reference, 'restarted')
    case.storage.cleanup_reference.assert_called_once_with()

    workloads = Mock()
    storage = Storage(SimpleNamespace(reporting=None), workloads)
    storage.read_after_reboot(case.reference, 'restarted')
    stage, *args = workloads.run.call_args.args
    assert stage == 'storage-after-reboot'
    assert dict(zip(args[::2], args[1::2], strict=True)) == {
        '--expected-boot-id': 'restarted', '--expected-sha256': 'ab' * 32,
        '--size-mib': '8', '--expected-uuid': 'volume-a',
        '--expected-fsroot': '/profile', '--expected-inode': '1234',
    }


@pytest.mark.parametrize('invalid', ['missing-write', 'no-reference', 'same-boot',
                                     'reference-from-new-boot', 'reference-from-earlier-boot'])
def test_invalid_observations_skip_read_and_release_reference(persistence, invalid):
    case = persistence
    if invalid == 'missing-write':
        case.write.result = None
        case.write.error = 'write interrupted'
    elif invalid == 'no-reference':
        del case.write.result['reference']
    elif invalid == 'same-boot':
        case.reboot.after = case.reboot.before
    elif invalid == 'reference-from-earlier-boot':
        case.reference['boot_id'] = 'unrelated'
    else:
        case.reference['boot_id'] = case.reboot.after.boot_id

    with pytest.raises(AssertionError):
        case.verify()
    case.storage.read_after_reboot.assert_not_called()
    case.storage.cleanup_reference.assert_called_once_with()


@pytest.mark.parametrize('result', [
    dict(exit_code=1, status='pass'),
    dict(exit_code=0, status='failed'),
    dict(exit_code=0, status='pass', telemetry={'error': 'missing sample'}),
])
def test_failed_read_releases_reference(persistence, result):
    case = persistence
    case.storage.read_after_reboot.return_value = dict(result, sha256=case.reference['sha256'])
    with pytest.raises(AssertionError):
        case.verify()
    case.storage.read_after_reboot.assert_called_once_with(case.reference, 'restarted')
    case.storage.cleanup_reference.assert_called_once_with()


@pytest.mark.parametrize('observed', [None, 'cd' * 32, 'ab' * 32], ids=['missing', 'different', 'matching'])
def test_post_reboot_reply_requires_observed_digest(persistence, observed):
    case = persistence
    expected = case.reference['sha256']
    reply = readback(case.reference)
    if observed is None:
        del reply['sha256']
    else:
        reply['sha256'] = observed
    shell = Mock()
    shell.run.return_value = SimpleNamespace(stdout=json.dumps(reply).encode(), returncode=0)
    resources = SimpleNamespace(reporting=None, remote='/fixture', shell=shell)
    storage = Storage(resources, Workloads(resources))
    case.storage.read_after_reboot.side_effect = storage.read_after_reboot

    with nullcontext() if observed == expected else pytest.raises(AssertionError, match='UFS readback'):
        case.verify()
    shell.run.assert_called_once()
    case.storage.cleanup_reference.assert_called_once_with()


@pytest.mark.parametrize('field, changed', [
    ('path', '/other/copy.bin'), ('filesystem_uuid', 'volume-b'),
    ('filesystem_root', '/other'), ('inode', 5678),
])
@pytest.mark.parametrize('missing', [False, True], ids=['different', 'missing'])
def test_same_digest_requires_original_file_identity(persistence, field, changed, missing):
    case = persistence
    reply = case.storage.read_after_reboot.return_value
    if missing:
        del reply[field]
    else:
        reply[field] = changed
    with pytest.raises(AssertionError, match=field):
        case.verify()
    case.storage.cleanup_reference.assert_called_once_with()


def test_interrupted_write_still_owns_one_cleanup():
    resources = SimpleNamespace(reporting=None, shell=Mock(), remote='/fixture', remote_evidence_excludes=set())
    workloads = Mock()
    workloads.run.side_effect = TimeoutError('interrupted write')
    storage = Storage(resources, workloads)
    with pytest.raises(TimeoutError, match='interrupted write'):
        storage.integrity(size_mib=8, seconds=10, retain_reference=True)
    assert 'results/' + STORAGE_REFERENCE in resources.remote_evidence_excludes
    storage.cleanup_reference()
    storage.cleanup_reference()
    resources.shell.run.assert_called_once()
    assert resources.shell.run.call_args.args[0][-1] == '/fixture/results/' + STORAGE_REFERENCE
    assert resources.shell.run.call_args.kwargs['purpose'] == 'cleanup'
