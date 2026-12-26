"""A successful close and uninstall are insufficient evidence of panel rendering."""
import pytest

from tests.flipctl import test_apps as apps


def check_lifecycle(frame, reporting):
    observation = {
        'install': {'ok': True}, 'launch': {'ok': True}, 'hosted_pids': [123],
        'frame': {'distinct_greys': 12}, 'running_uninstall_refused': {'ok': False},
        'closed_via_input': True, 'remove': {'ok': True}, 'files_removed': True,
        'inventory_restored': True, 'isolated_instance_stopped': True,
        'post_close_frame': frame,
    }

    def run_application(action):
        assert action == 'apps-lifecycle'
        return {'exit_code': 0, 'ok': True, 'observation': observation, 'steps': []}

    apps.test_app_manager_install_run_close_uninstall(run_application, reporting, lambda: None)


@pytest.fixture
def rendered_frame():
    return dict(x=0, y=0, width=256, height=144, bytes=36864, distinct_greys=2)


def test_rendered_panel_after_app_close(rendered_frame, reporting):
    check_lifecycle(rendered_frame, reporting)


@pytest.mark.parametrize('change', [
    {'distinct_greys': 1}, {'width': 128, 'bytes': 18432}, {'height': 143},
    {'x': 1}, {'y': 1}, {'bytes': 36863},
])
def test_invalid_post_close_frame_fails_even_after_successful_removal(rendered_frame, change, reporting):
    with pytest.raises(AssertionError, match='post-close panel'):
        check_lifecycle({**rendered_frame, **change}, reporting)
