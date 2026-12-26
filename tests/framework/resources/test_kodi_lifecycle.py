"""Kodi lifecycle samples must belong to kodi.service, even with other sessions."""
from pathlib import PurePosixPath
import re
from types import SimpleNamespace

import pytest

pytest.importorskip('pwd', reason='The on-device FlipCTL helper imports the Unix account module')
from tests.flipctl import agent


GROUP = '/system.slice/kodi.service'


@pytest.fixture
def host(monkeypatch):
    state = SimpleNamespace(group=GROUP, pids=['42'], memberships={'42': '0::' + GROUP + '\n'},
                            status='active', pgrep_error=False, binary='kodi.bin')

    def run(argv, **kwargs):
        if argv == ['systemctl', 'is-active', 'kodi.service']:
            return SimpleNamespace(stdout=state.status + '\n')
        if argv == ['systemctl', 'show', '--property=ControlGroup', '--value', 'kodi.service']:
            return SimpleNamespace(stdout=state.group + '\n')
        if argv == ['systemctl', 'stop', 'kodi.service']:
            state.status, state.group = 'inactive', ''
            state.memberships['42'] = state.after_stop
            return
        if argv == ['systemctl', 'start', '--no-block', 'kodi.service']:
            state.status, state.group = 'active', GROUP
            state.memberships['42'] = '0::' + GROUP
            return
        if argv[:2] == ['pgrep', '-x']:
            pids = state.pids if re.fullmatch(argv[2], state.binary) else []
            return SimpleNamespace(returncode=2 if state.pgrep_error else int(not pids),
                                   stdout=''.join(pid + '\n' for pid in pids))
        pytest.fail(f'Unexpected probe {argv}')

    def proc(path):
        assert path.parent.parent == PurePosixPath('/proc') and path.name == 'cgroup'
        item = state.memberships.get(path.parent.name)
        if item is None:
            raise FileNotFoundError
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(agent, 'subprocess', SimpleNamespace(run=run))
    def path(value):
        if value == '/etc/profile_origin':
            return SimpleNamespace(read_text=lambda: 'origin_stock_name=@TV_01')
        if value == '/sys/class/drm':
            connector = SimpleNamespace(parent=SimpleNamespace(name='card0-HDMI-A-1'), read_text=lambda: 'connected')
            return SimpleNamespace(glob=lambda pattern: [connector] if 'HDMI' in pattern else [])
        return SimpleNamespace(read_text=lambda: proc(PurePosixPath(value)))

    monkeypatch.setattr(agent, 'Path', path)
    monkeypatch.setattr(agent, 'JOURNAL', [])
    ticks = iter(range(100))
    monkeypatch.setattr(agent, 'time', SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda _: None))
    return state


@pytest.mark.parametrize('other', ['/user.slice/session-3.scope', GROUP + '-other', '/system.slice/not-kodi.service'])
def test_active_unit_and_an_unrelated_player_are_insufficient(host, other):
    host.memberships['42'] = '0::' + other + '\n'
    assert agent.kodi_samples(4) == []


@pytest.mark.parametrize('suffix', ['', '/worker.scope'])
def test_service_process_can_follow_unrelated_and_exited_processes(host, suffix):
    host.pids = ['10', '15', '42']
    host.memberships.update({'10': '0::/user.slice/app.scope\n', '42': '0::' + GROUP + suffix + '\n'})
    assert agent.kodi_running()


@pytest.mark.parametrize('group', ['', '/'])
def test_ambiguous_unit_group_cannot_establish_liveness(host, group):
    host.group = group
    assert not agent.kodi_running()


def test_disappearing_process_does_not_count(host):
    host.memberships.clear()
    assert not agent.kodi_running()


def test_empty_process_list(host):
    host.pids.clear()
    assert not agent.kodi_running()


def test_probe_errors_cannot_confirm_shutdown(host):
    host.pgrep_error = True
    with pytest.raises(RuntimeError, match='pgrep'):
        agent.kodi_running()


def test_unreadable_membership_cannot_confirm_shutdown(host):
    host.memberships['42'] = PermissionError('unreadable')
    with pytest.raises(PermissionError):
        agent.kodi_running()


def test_missing_unified_membership_cannot_confirm_shutdown(host):
    host.memberships['42'] = '1:name=systemd:/system.slice/kodi.service'
    with pytest.raises(RuntimeError, match='No unified cgroup'):
        agent.kodi_running()


def test_inactive_unit_with_a_surviving_member_fails_and_restores_service(host):
    host.after_stop = '0::' + GROUP
    with pytest.raises(RuntimeError, match='left Kodi running'):
        agent.mediabox('TV')
    assert host.status == 'active'


def test_unrelated_player_does_not_block_stop_and_restart(host):
    host.after_stop = '0::/user.slice/session-3.scope'
    result = agent.mediabox('TV')
    assert result['stopped'] == {'unit': 'inactive', 'kodi_running': False}
    assert len(result['alive_samples']) == len(result['restarted_samples']) == 3


def test_player_name_requires_a_literal_dot(host):
    host.binary = 'kodiXbin'
    assert not agent.kodi_running()
