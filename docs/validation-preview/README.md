# Flipper One validation preview

These are offline proposals for review against [0b27892](https://github.com/flipperdevices/flipperone-testing/tree/0b27892956fa03b54159e42849b09448e4cb9d95). No product tests change when this branch is checked out.

I ran the checks on a Windows PC with Python 3.12.16 and pytest 9.2.0. A Raspberry Pi 4 was available but did not run these cases. All inputs were synthetic. I had no Flipper One, HDMI analyzer or live network controller for these runs.

## What still needs a lab

| Issue | Offline result | Requested verification |
| --- | --- | --- |
| [#20](wireless20.patch) | 15 tests of Bluetooth and Wi-Fi selection by model, driver, USB parent and PHY association | Capture the resolved HCI and Wi-Fi PHY device paths and USB topology for the target revision. Confirm whether btusb and mt7921u both belong to 2-1.1 with and without an identical external adapter. The shared product ID alone cannot establish this. |
| [#21 and #24](hdmi21.md) | 5 simulated playback checks for [pause stability](hdmi21.patch) | Compare the last three receiver CRC samples with real Kodi overlay timing and serial sampling intervals. A late overlay transition could reject valid playback. |
| [#25](network25/README.md) | 117 forwarding and chronology tests | Collect controller events and traffic on both sides of a real routed link, including a direct-delivery control. Reused observations can be indistinguishable. |
| [#29](panel29.md) | Source review only | Correlate a producer-side presentation event with app exit and confirm a subsequent input takes effect. Equal pixels cannot prove staleness. |
| [#37](release37/) | 116 tests of records and aggregate reconciliation | Review the actual RC report, board revision and artifacts together. A complete record can still describe a failed run. Release sign-off stays with the team. |

## Reproduce

From this directory, run the two standalone suites with assertions enabled.

~~~sh
python -B -m pytest -q --disable-plugin-autoload network25 release37
~~~

For #37, run the following from release37 with a report and its scenario record. Supply the expected build and board revision independently.

~~~sh
python check_scenarios.py report.md record.json --candidate BUILD --revision BOARD
~~~

The checks compare seven scenario records and validate the report totals separately. Variant counts need not equal scenario counts. Rejecting a bare OK as evidence is a proposed heuristic. The checker cannot verify linked contents or bind the report narrative to the record. Compare both inputs manually.

To reproduce the two optional patches, use a disposable checkout of this branch with the project's test dependencies. From its root run

~~~sh
git apply --check docs/validation-preview/wireless20.patch docs/validation-preview/hdmi21.patch
git apply docs/validation-preview/wireless20.patch docs/validation-preview/hdmi21.patch
python -B -m pytest -q --disable-plugin-autoload --noconftest -p fone_testing.pytest_plugin.reporting tests/framework/resources/test_bluetooth_identity.py tests/framework/resources/test_wifi_identity.py tests/framework/resources/test_hdmi_pause.py
~~~

These 20 cases simulate observations. Keep both patches experimental until the board and analyzer traces are available.
For #30, any optional reference_data in the scenario must match the setup. Matching labels alone cannot establish file identity.
