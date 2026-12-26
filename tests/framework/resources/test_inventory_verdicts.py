"""Exercise product inventory verdicts with synthetic Linux observations."""
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from tests.linux.audio import test_initialization as audio
from tests.linux.controls import test_initialization as controls
from tests.linux.display import test_initialization as display

REPORT = SimpleNamespace(step=lambda title: nullcontext(), attach_json=lambda title, value: None)


@pytest.mark.parametrize('name,driver', [
    ('Flipper One Buttons', 'flipper-one-input'),
    ('Flipper One Touchpad', 'flipper-one-input'),
    ('Flipper One Haptic', 'flipper-one-haptic'),
    ('rk805 pwrkey', 'rk805-pwrkey'),
])
def test_input_requires_event_on_matched_device(name, driver):
    check = controls.TestControlsInitialization().test_input_device_initialized
    good = dict(name=name, driver=driver, events=['event4'])
    check(dict(input=[good]), name, driver, REPORT)
    for bad in (dict(good, driver='other'), dict(good, events=[])):
        with pytest.raises(AssertionError):
            check(dict(input=[bad, dict(good, name='unrelated')]), name, driver, REPORT)


@pytest.mark.parametrize('name', ['link', 'wifi', 'eth0', 'eth1'])
def test_rgb_requires_three_colors_on_same_led(name):
    check = controls.TestControlsInitialization().test_rgb_led_initialized
    good = dict(name='flipper-one:rgb:'+name, driver='flipper-one-leds', colors=['blue','green','red'])
    check(dict(leds=[good]), name, REPORT)
    for color in good['colors']:
        bad = dict(good, colors=[x for x in good['colors'] if x != color])
        with pytest.raises(AssertionError):
            check(dict(leds=[bad, dict(good, name='unrelated')]), name, REPORT)


@pytest.mark.parametrize('missing', ['playback','capture','control'])
def test_analog_requires_every_node(missing):
    check = audio.TestAudioInitialization().test_analog_audio_initialized
    codec = dict(compatible=['nuvoton,nau8822'], driver='nau8822')
    card = dict(id='NAU8822', driver='asoc-simple-card', playback=True, capture=True, control=True)
    check(dict(i2c=[codec], sound=[card]), REPORT)
    with pytest.raises(AssertionError):
        check(dict(i2c=[codec], sound=[dict(card, **{missing:False})]), REPORT)


@pytest.mark.parametrize('name', ['HDMI','DP0'])
def test_digital_requires_correct_card(name):
    check = audio.TestAudioInitialization().test_digital_audio_initialized
    card = dict(id=name, driver='asoc-simple-card', playback=True, control=True)
    check(dict(sound=[card]), name, REPORT)
    for field in ('control', 'playback'):
        with pytest.raises(AssertionError):
            check(dict(sound=[dict(card, **{field:False}),dict(card,id='other')]), name, REPORT)


def test_display_mode_must_be_on_connected_output():
    check = display.TestDisplayInitialization().test_display_initialized
    panel = dict(driver='flipper_one_display', devnode=True,
                 connectors=[dict(status='connected', modes=['256x144'])])
    check(dict(drm=[panel]), REPORT)
    mismatched = [dict(status='disconnected', modes=['256x144']),
                  dict(status='connected', modes=['1920x1080'])]
    for bad in (dict(panel, connectors=mismatched), dict(panel, devnode=False)):
        with pytest.raises(AssertionError):
            check(dict(drm=[bad]), REPORT)
