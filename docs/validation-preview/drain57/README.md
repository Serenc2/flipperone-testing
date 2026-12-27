# Issue 57 · Offline battery snapshot comparison

Run from this directory with Python 3. Tested on Windows with Python 3.12.16
and pytest 9.2.0 using synthetic inputs only. The CLI uses the standard library.

```sh
python drain57.py example.json --max-gap-ms 10000
python -m pytest -q
```

The example reports a change of −1 percentage point between the first and
last readings. Both observations report the charger online. The result says
nothing about continuity between samples or the cause of the change.

## Input

Use a JSON array in capture order. Wrap each Linux inventory `power_supply`
list in the sample metadata shown in `example.json`. The metadata is local
to this tool and must be supplied by the recorder. Use a stable pseudonymous
board ID and a fresh session ID after any recording interruption or reboot.
Keep consecutive integer sample numbers and strictly increasing integer
milliseconds from one monotonic clock. Preserve gaps in the sequence.
Choose the maximum interval from the capture plan. The example interval
is illustrative.

Each sample must have one present `bq28z620-0` battery with a 0–100 integer
percentage and one online `bq257xx-charger` USB supply. Preserve sysfs
values as strings. A TCPM entry alone cannot qualify. Missing observations,
changed identities, sequence gaps, excessive intervals or unusable required
readings yield `inconclusive`. Unreadable input and JSON syntax errors are CLI errors.

## Target validation still needed

Confirm the supply names and field semantics on the target revision against
`tests/linux/board_expectations.py` and
`src/fone_testing/platforms/linux/remote/inventory.py`.
This tool trusts the metadata and cannot detect unrecorded interruptions.
It does not measure current, USB power direction or negotiated power.
The target checks described in `docs/product/power.md` remain outstanding.
A Raspberry Pi 4 was available but unused. No Flipper One hardware was tested.
