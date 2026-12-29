# Compare USB Ethernet before and after a monitor handoff

For [issue #43](https://github.com/flipperdevices/flipperone-testing/issues/43), collect evidence on the DUT using a local console or another management path. The helpers read sysfs and configfs and print JSON. They do not switch roles, restart services, send traffic or read serial numbers. They require Python 3 and read access to the selected attributes.

## Runbook on the DUT

Use one baseline for both attempts. Save `first-return.json` and `reconnect.json` separately and keep the elapsed time, the manual host result and the host-side record for each attempt. Device fields alone do not establish end-to-end host connectivity.

1. Prepare the DUT. Open a local console on the DUT, connect the USB-C1 port to the computer and confirm that USB Ethernet works on the computer.
2. Take the baseline with USB Ethernet working on USB-C1:

   ```sh
   python3 tools/usb_eth_state.py > before.json
   ```

   Check that none of the five fields in `before.json` is `null`. A missing baseline value makes both comparisons incomplete.
3. Start the runner on the computer that has the USB Ethernet interface, from the checkout root:

   ```sh
   python3 tools/usb_eth_retest.py --baseline before.json \
       --host-interface usb0 --ping-target <DUT address>
   ```

   Find the interface name on the computer with `ls /sys/class/net`. Use `--out DIR` to write the result files to another directory. The default is the current directory. The runner reads the host carrier from `/sys/class/net/<interface>/carrier` on this computer and pings the target once per attempt. If an option is not given or the value cannot be read, the matching field is `null` and the summary warns that host evidence is missing. Use `--host-sysfs DIR` only when the host sysfs is mounted at another path.
4. Move the USB-C cable from USB-C1 to the monitor. Wait about 10 seconds until the monitor and its USB hub are detected, then press Enter.
5. Move the cable back to the computer once. Press Enter to capture `first-return.json`.
   Enter the elapsed time in seconds from moving the cable back to this snapshot. Enter whether USB Ethernet works on the computer now (`yes` or `no`). Leave an answer blank if it was not measured. The runner stores `null` and prints `not recorded`.
6. Do not reconnect before step 5 is captured. Then disconnect and reconnect the cable at the computer once for the workaround reconnect. Press Enter to capture `reconnect.json`. Enter the elapsed time and host result for this attempt.
7. Check the console output and the two JSON files. Both comparisons use the same `before.json`. Each file contains `attempt`, `captured_at`, `elapsed_seconds`, `host_connected`, `host` and `comparison`. `host_connected` is the manual answer and is `true`, `false` or `null`. `host` is the automatic record from this computer:

   - `interface`: interface name used for the carrier reading.
   - `carrier`: host carrier reading, `"1"` or `"0"`, or `null` if unreadable.
   - `ping_target`: address passed to ping.
   - `ping`: `true` when the ping succeeded, `false` when it failed, `null` when no target was given or ping could not run.
   - `captured_at`: UTC time of the host record for this attempt.

   The host record is stored outside `comparison`. `comparison` contains device fields only.

## Reading the result

`comparison` contains `before`, `after`, `changed`, `missing` and `status`.

- `link-up`: all five fields are observed and the device reports role `device`, a bound gadget, UDC state `configured`, a high or super speed and carrier `1`. This is a device-side observation only. The host result is recorded separately.
- `link-down`: all five fields are observed and at least one does not match the condition above. The failure state from the original logs (`not attached`, `unknown`, carrier `0` with a bound gadget) is `link-down`.
- `incomplete`: at least one field is `null` in the baseline or the attempt. The runner prints the missing field names and a warning. Do not count an incomplete attempt as recovery, even when `changed` is empty or the other fields look healthy.

A missing `elapsed_seconds` or `host_connected` is printed as `not recorded` and stored as `null`. A missing host evidence field is printed as `missing` and stored as `null`. When any host evidence field of `interface`, `carrier`, `ping_target` or `ping` is missing, the summary prints `warning: host evidence missing` with the field names and says not to count the attempt as recovery. A missing value is not treated as a successful result. The runner does not guess the interface name or ping target.

The comparison tracks the fixed interface name `flipusb0`. An empty `changed` list means the five recorded fields match, even if some are unknown in both snapshots. It cannot establish that the same adapter returned. If the network interface is renamed, the helper does not follow it. Carrier is read independently from the interface currently named `flipusb0`, even if no unique NCM owner is visible. In that case, do not attribute its carrier to the original gadget. Verify device continuity separately.

The helper matches the NCM function owning `flipusb0` and reads its bound controller. An empty UDC binding yields `false`. Missing, inaccessible, ambiguous or unrecognized values yield `null`. The kernel speed string `UNKNOWN` is normalized to `unknown`. A role is shown only when a single USB role switch is visible. Verify separately that it corresponds to USB-C1. Observations are sequential and can straddle a state transition. A successful command means the snapshot was produced, regardless of link health. The snapshots cannot establish the driver cause.

## Single snapshots without metadata

The plain commands remain available when only a single comparison is needed:

```sh
python3 tools/usb_eth_state.py > before.json
python3 tools/usb_eth_state.py --before before.json > first-return.json
python3 tools/usb_eth_state.py --before before.json > reconnect.json
```

These files contain only `before`, `after`, `changed`, `missing` and `status`. They have no `elapsed_seconds` or `host_connected` metadata. When a comparison has missing values, the tool also prints a warning on stderr.

## Offline tests

Run the fixtures with:

```sh
python3 -m pytest -q tests/framework/transport/test_usb_eth_state.py tests/framework/transport/test_usb_eth_retest.py
```

They use only temporary sysfs fixture trees and do not need a Flipper One.
