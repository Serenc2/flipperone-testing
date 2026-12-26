# Release bench record

Copy this worksheet for [one setup](https://github.com/flipperdevices/flipperone-testing/issues/33) and link it from Appendix A of the [release report](report-template.md). Replace each blank with an observed value or a named blocker. Keep the same device, display and cable throughout the run. Record substitutions as a new setup.

## Before testing

| Record | Selected configuration |
| --- | --- |
| Run ID, date, evidence directory and test repository revision | |
| Bench ID, Flipper One hardware revision and board configuration | |
| Supported source build, bundle link and component manifest | |
| Target RC build, bundle link and component manifest | |
| Installed MCU, boot menu, kernel, Device Tree, Linux build and FlipCTL versions | |
| Starting profile, root subvolume, selected boot entry and expected profile after update | |
| Power source, battery readiness and independent console access | |
| Display model, input, DUT port, cable and adapter or dock | |
| Advertised modes, expected mode for the selected build and audio route | |
| Reference A/V file, source, SHA-256, duration, codecs, expected picture and audible cue | |
| Reference user file, original digest and path, setting and starting value | |
| Recovery procedure link and revision, restore image ID, prerequisites and recovery owner | |

Confirm the source-to-RC path is supported. Save the initial state and a copy of the reference file off-device. For [persistence](https://github.com/flipperdevices/flipperone-testing/issues/30) and [transfers](https://github.com/flipperdevices/flipperone-testing/issues/31), compare the retrieved copy with that original and record the interface and boot identity for each observation.

## DisplayPort and playback

Complete [DisplayPort](https://github.com/flipperdevices/flipperone-testing/issues/35) before using it for [Media Box playback](https://github.com/flipperdevices/flipperone-testing/issues/36). Record the negotiated resolution and refresh rate from the active output separately from the advertised mode list. Observe the physical display. If DP audio is outside release scope, mark that column out of scope.

| Connection timing | Negotiated mode | Visible picture | Audio on same output | Limitations and evidence |
| --- | --- | --- | --- | --- |
| Connected before boot | | | | |
| Connected after boot | | | | |
| Unplugged and reconnected | | | | |

Boot TV-Media-Box. Record the selected file and output, visible motion, audible cue, pause, seek target and observed position, resume, stop and return to a usable interface. Attach separate observations for each selected output. See [audio and video criteria](../product/audio-video.md).

The [automated HDMI smoke check](../../tests/e2e/mediabox/test_mediabox_hdmi.py) uses a 1080p60 analyzer configuration. Its [fixture](../../tests/e2e/mediabox/fixtures/mediabox-smoke.mp4) is a 36-second AVC video at 1920 × 1080, 30 fps, 102,644 bytes. SHA-256 `5b8154e41c6f0849f8fe5735ee0290de94593b0e035f24396cf1c1c114271de7`. The [profile helper](../../tests/linux/profiles/live_agent.py) stages it at `/var/lib/fone-mediabox-smoke/smoke.mp4` in the test clone. It has no audio track. Use the selected A/V file above for audio and seek evidence.

## Restore between scenarios

1. Save results before restoring. Record the scenario, starting and ending builds, observed deviations and evidence link.
2. Record the next scenario's required starting state. If recovery is needed, follow the procedure recorded above and verify the [boot and recovery checks](../product/linux/boot-recovery.md). For managed profile changes, follow the [profile cleanup workflow](../automation/linux-profile-tests.md).
3. Recheck the expected build, profile, root, boot entry, display and audio routes. For a managed clone, retain the [restoration assertions](../../tests/linux/profiles/assertions.py) for the profile catalog, boot entries and original state. Confirm the saved data against its original digest where applicable.
4. Record the restored state, verification evidence and remaining limitations. If the state differs, mark dependent checks blocked and link the recovery task.
