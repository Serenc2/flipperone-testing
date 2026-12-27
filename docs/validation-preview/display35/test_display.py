"""All example values are synthetic. No Flipper One hardware used."""
import pytest
from validate_display import ACTIONS, PHASES, validate


@pytest.fixture
def pair():
    common = dict(board_revision='example-board', candidate_build='example-rc',
                  display_model='example-display', cable='example-cable')
    setup = dict(common, display_port='USB-C1', expected_mode='1920x1080@60',
                 media_file='reference.mp4', audio_path='display speakers')
    record = dict(setup=setup, scenarios={
        n:dict(verdict='pass', evidence='fixture-' + n) for n in ['35','36']})
    dp = dict(completed_at='2026-01-01T09:00:00Z', audio_in_scope=True,
              limitations='No observed issues')
    for phase in PHASES:
        dp[phase] = dict(port='USB-C1',mode='1920x1080@60', image=True,
                         audio_on_same_output=True, evidence='fixture-'+phase)
    media = dict(started_at='2026-01-01T12:01:00+03:00', displayport_declared=True,
                 output='DisplayPort', port='USB-C1', media_file='reference.mp4',
                 audio_path='display speakers', limitations='No observed issues')
    media.update(dict.fromkeys(ACTIONS,True))
    return record,dict(common,displayport=dp,media_box=media)


def test_consistent(pair):
    assert not validate(*pair)


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('key', ['display_model', 'cable'])
def test_conflicting_phase_setup(pair, phase, key):
    record, obs = pair
    for name in PHASES:
        obs['displayport'][name][key] = record['setup'][key]
    obs['displayport'][phase][key] = 'different-' + key
    assert validate(*pair) == [phase + ' mismatched ' + key]


@pytest.mark.parametrize('keys', [(), ('display_model',), ('cable',), ('display_model', 'cable')])
def test_optional_phase_setup(pair, keys):
    record, obs = pair
    for phase in PHASES:
        obs['displayport'][phase].update({key: record['setup'][key] for key in keys})
    assert not validate(*pair)


@pytest.mark.parametrize('key', ['display_model', 'cable'])
@pytest.mark.parametrize('value', [None, '', ' ', 'unknown', False, 42, [], {}])
def test_invalid_phase_setup(pair, key, value):
    pair[1]['displayport']['reconnect'][key] = value
    assert validate(*pair) == ['reconnect mismatched ' + key]


@pytest.mark.parametrize('phase',PHASES)
@pytest.mark.parametrize('key,value',[('mode','1280x720@60'),('image',False),
                                      ('audio_on_same_output',False),('port','USB-C2'),
                                      ('evidence','')])
def test_mismatched_phase(pair,phase,key,value):
    pair[1]['displayport'][phase][key]=value
    assert validate(*pair)


@pytest.mark.parametrize('phase',PHASES)
def test_missing_phase(pair,phase):
    del pair[1]['displayport'][phase]
    assert validate(*pair)


def test_audio_out_of_scope_for_display_only(pair):
    dp=pair[1]['displayport']
    dp['audio_in_scope']=False
    for name in PHASES:
        del dp[name]['audio_on_same_output']
    assert not validate(*pair)
    pair[1]['media_box']['audio']=False
    assert validate(*pair)


@pytest.mark.parametrize('action',ACTIONS)
def test_playback_interaction(pair,action):
    pair[1]['media_box'][action]=False
    assert validate(*pair)


@pytest.mark.parametrize('key',['board_revision','candidate_build','cable','display_model'])
def test_different_setup(pair,key):
    pair[1][key]='changed'
    assert validate(*pair)


@pytest.mark.parametrize('key',['media_file','audio_path','port'])
def test_wrong_media_path(pair,key):
    pair[1]['media_box'][key]='other'
    assert validate(*pair)


@pytest.mark.parametrize('start',['2026-01-01T12:00:00+03:00','2026-01-01T08:59:00Z',
                                  '2026-01-01T15:00:00','not a timestamp'])
def test_dp_prerequisite_order(pair,start):
    pair[1]['media_box']['started_at']=start
    assert validate(*pair)


def test_hdmi_without_displayport(pair):
    pair[0]['scenarios']['35']=dict(verdict='blocked',reason='No fixture',user_impact='Untested')
    del pair[1]['displayport']
    assert validate(*pair)
    media=pair[1]['media_box']
    media.update(output='HDMI',port='HDMI1')
    assert validate(*pair)
    media['displayport_declared']=False
    assert not validate(*pair)


def test_recording_failure_is_allowed(pair):
    pair[0]['scenarios']['36'].update(verdict='fail',user_impact='Pause unavailable')
    assert validate(*pair)
    pair[1]['media_box'].update(pause=False,limitations='Pause unavailable')
    assert not validate(*pair)


@pytest.mark.parametrize('x',[None, 'yes', 1, 0])
def test_no_truthy_coercion(pair,x):
    pair[1]['media_box']['play']=True
    pair[1]['media_box']['video']=x
    assert validate(*pair)


@pytest.mark.parametrize('offset', ['+01:65', '-01:60', '+0165', '-0060',
                                    '+01:02:60', '-010260', '+00:60:00.25'])
def test_invalid_offset_component_cannot_be_normalized(pair, offset):
    # The dates are separated so ordering alone cannot explain rejection.
    pair[1]['media_box']['started_at'] = '2026-01-02T12:00:00' + offset
    assert '36 missing start time or UTC offset' in validate(*pair)


def test_invalid_completion_offset_is_rejected(pair):
    pair[1]['displayport']['completed_at'] = '2026-01-01T09:00:00+01:65'
    assert '35 missing completion time or UTC offset' in validate(*pair)


@pytest.mark.parametrize('value', [
    '2026-01-02T12:00:00Z', '2026-01-02 12:00:00-03:30', '20260102T120000+0545',
    '2026-01-02T12:00+01', '2026-01-02T12:00:00.125+05:59',
    '2026-01-02T12:00:00+01:02:59.25', '20260102T120000-010259',
])
def test_valid_offset_forms_keep_working(pair, value):
    pair[1]['media_box']['started_at'] = value
    assert not validate(*pair)
