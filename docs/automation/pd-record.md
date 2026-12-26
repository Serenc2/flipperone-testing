# USB-C1 PD record check

Use this offline check for [issue 26](https://github.com/flipperdevices/flipperone-testing/issues/26). It compares two JSON objects. It never controls a port or acquires measurements.

From the repository root in the [test environment](setup.md), run

```sh
python -m tools.check_pd_record plan.json observed.json
python -m pytest -q tests/framework/resources/test_pd_record.py
```

## Plan and observations

Before the run, retain a versioned plan for one supported board and build. Both files need the same nonempty strings for `run`, `revision`, `build`, `mcu_firmware`, `boot_firmware` and `port` (exactly `USB-C1`).

The plan contains a `sink` profile. Set `source` to a second profile when output is supported for this revision and build. Otherwise explicitly set it to JSON null. Each profile contains

- `contract`, a canonical string identifying the complete expected negotiated contract, including its voltage and current
- `load`, the known load identifier
- `vbus_mv` and `current_ma`, each a two-number array of inclusive lower and upper bounds supplied by the bench owner

For sink and reconnect, omit `source_disconnected` or set it to false. Use current magnitudes. The DUT role defines the direction. No electrical limits are supplied by this tool.

The observation file contains a `samples` array in the order below. Every row requires `phase`, a strictly increasing nonnegative `elapsed_ms` and an `evidence` reference to the capture or observation. Use the measured contract, load ID, VBUS and current in each powered row. Measured values are numbers in the same units as the corresponding bounds.

| Phase | Required observations |
| --- | --- |
| `sink` | `role` is `sink`, `contract`, `load`, `vbus_mv`, `current_ma`, `responsive` is true |
| `battery` | `source_disconnected`, `battery_ready`, `on_battery` and `responsive` are true. Omit `contract` or use null |
| `reconnect` | Same fields and expected profile as sink. Supply the new negotiation and measurements |
| `source` | Only when declared. `role` is `source`, with `contract`, `load`, `vbus_mv` and `current_ma` |

Keep both files, raw captures and the tool output together. Exit code 0 confirms that the supplied values match the declared plan. Exit code 1 reports the first missing, invalid or inconsistent item. The check cannot establish when the plan was written, verify external evidence, establish continuous responsiveness between samples, or determine hardware support. [Power test scope](../product/power.md) still requires target measurements.
