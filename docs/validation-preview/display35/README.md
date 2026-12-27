# DisplayPort phase consistency for issue 35

Run from this directory in PowerShell with Python 3.11+ and pytest.
Use your completed RC record and display observations for the second command.

```powershell
python -m pytest -q test_display.py
python validate_display.py rc.json observations.json
```

For an executed DisplayPort case, each of `before_boot`, `after_boot` and
`reconnect` may repeat `display_model`, `cable`, both, or neither. Each supplied
value must be a valid string matching the corresponding RC `setup` value
exactly. Omit an unrecorded optional field. Explicit nulls, placeholders
and conflicting labels are rejected. The shared setup remains required.

Matching labels cannot establish that the same physical unit or cable was
used. A missing phase label provides no independent confirmation. Verify
the actual equipment and image and audio evidence separately.

Synthetic tests on Windows with Python 3.12.16 and pytest 9.2.0 cover
the 44 existing cases, six phase conflicts, four compatible field combinations
and 16 invalid values. No device was connected for these tests.

Issue 36 adds 15 timestamp cases (85 total). Overflowing UTC offset minutes or seconds can shift a playback observation across the setup boundary. Check reported times against the real playback and display traces. The Raspberry Pi 4 was available but unused.
