# HDMI pause regression

Base [0b27892](https://github.com/flipperdevices/flipperone-testing/tree/0b27892956fa03b54159e42849b09448e4cb9d95). The [documented smoke](https://github.com/flipperdevices/flipperone-testing/blob/0b27892956fa03b54159e42849b09448e4cb9d95/docs/product/audio-video.md#L43-L46) allows time for Kodi's pause overlay to settle. The [original check](https://github.com/flipperdevices/flipperone-testing/blob/0b27892956fa03b54159e42849b09448e4cb9d95/tests/e2e/mediabox/test_mediabox_hdmi.py#L13-L17) accepts any run of three equal nonzero receiver CRCs, even when later samples no longer agree.

## Reproduce

Start with a clean checkout at the pinned revision and its normal test environment. Copy only tests/framework/resources/test_hdmi_pause.py from the proposed change. Then run

```sh
python -m pytest -q tests/framework/resources/test_hdmi_pause.py --tb=short
```

The test calls the product exercise() with simulated analyzer windows, Kodi positions and no physical actions. Both [1, 1, 1, 2, 3, 4] and [1, 1, 1, 2, 2] were accepted on the original code, causing two expected-failure assertions to fail. Three valid traces passed. Apply the proposed change to tests/e2e/mediabox/test_mediabox_hdmi.py and repeat. The same three-sample requirement now applies to the end of the pause window. The checks for play, resume, player position and cleanup remain unchanged.

## Results and limits

On Windows all five cases passed after the change. The framework resources group passed 65 cases including those five. Sixteen separate local probes covered static play and resume, dropped signal, sync loss, timing mode, short and zero-CRC windows, delayed overlay settling, speed and position drift, including the existing 0.25-second boundary.

The [analyzer](https://github.com/flipperdevices/flipperone-testing/blob/0b27892956fa03b54159e42849b09448e4cb9d95/src/fone_testing/infrastructure/equipment/hdmi.py#L63-L69) requests an eight-second window and sleeps 0.7 seconds after each query. Serial response times vary, so the final three samples represent no guaranteed duration. The proposed rule assumes the overlay settles by these final observations. A legitimate late overlay change could now fail and should be reviewed against leased traces before adoption. The bundled fixture is 36 seconds at 30 fps, while the analyzer checks 1080p60 timing. The synthetic player does not model actual playback latency or clip exhaustion. This is evidence about the verdict logic only. It cannot establish image identity, physical HDMI behavior or audio output.
