# Compare USB Ethernet before and after a monitor handoff

For [issue #43](https://github.com/flipperdevices/flipperone-testing/issues/43), collect evidence on the DUT using a local console or another management path. The helper reads sysfs and configfs and prints JSON. It does not switch roles, restart services, send traffic or read serial numbers. It requires Python 3 and read access to the selected attributes.

1. Confirm USB Ethernet works on the computer through USB-C1. From the checkout root, run the first command below.
2. Transfer the cable to the monitor and confirm the monitor and its USB hub have appeared.
3. Return to the computer once. Run the second command before trying an extra reconnect. Record elapsed time and the observed host behavior separately.
4. If you try another reconnect, keep its observations separate from the first return.

```sh
python3 tools/usb_eth_state.py > before.json
python3 tools/usb_eth_state.py --before before.json
```

Use a new filename for each baseline. The comparison lists changed fields and retains both snapshots. A device role and a bound gadget can coexist with UDC state `not attached`, current speed `unknown` and carrier `0`. That combination describes the observed state. It cannot identify the cause or establish successful data transfer.

The helper matches the NCM function owning `flipusb0` and reads its bound controller. An empty UDC binding yields `false`. Missing, inaccessible, ambiguous or unrecognized values yield `null`. The kernel speed string `UNKNOWN` is normalized to `unknown`. A role is shown only when a single USB role switch is visible. Verify separately that it corresponds to USB-C1. Observations are sequential and can straddle a state transition. A successful command means the snapshot was produced, regardless of link health.

The comparison tracks the fixed interface name `flipusb0`. An empty `changed` list means the five recorded fields match, even if some are unknown in both snapshots. It cannot establish that the same adapter returned. If the network interface is renamed, the helper does not follow it. Carrier is read independently from the interface currently named `flipusb0`, even if no unique NCM owner is visible. In that case, do not attribute its carrier to the original gadget. Verify device continuity separately.

Run the offline tests with `python -m pytest -q tests/framework/transport/test_usb_eth_state.py`. They use only temporary fixture trees.
