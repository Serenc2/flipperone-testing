# Check the RC entry smoke record

Use this optional check for the four scenarios in [#27](https://github.com/flipperdevices/flipperone-testing/issues/27) before preparing the [QA assessment](https://github.com/flipperdevices/flipperone-testing/issues/37). Follow the [release cycle](cycle.md) and [report guidance](report.md). The release owner records the decision and accepted risks separately.

Install the [test environment](../automation/setup.md). From the repository root, supply the exact candidate build and hardware revision independently of the record.

~~~sh
python -m tools.rc_smoke results.json --candidate rc-42 --revision f2
~~~

The following partial example is deliberately pending. Replace these illustrative values with observations for one target. Keep existing release scenarios in the file if present.

~~~json
{
  "setup": {
    "candidate_build": "rc-42",
    "board_revision": "f2",
    "boot_profile": "Desktop"
  },
  "scenarios": {
    "30": {
      "issue": "https://github.com/flipperdevices/flipperone-testing/issues/30",
      "verdict": "blocked",
      "reason": "No battery available",
      "user_impact": "Persistence after battery shutdown remains unverified."
    }
  }
}
~~~

Each row uses the matching issue URL. The default profile comes from setup. Set boot_profile on a row to record a different profile. Explicit row builds and revisions must match the target.

| Key | Observation to record |
| --- | --- |
| 28 | The expected profile is controllable after cold boot and normal restart. |
| 29 | Physical controls work during an action and after returning from the app. |
| 30 | Switching to battery and shutting down normally preserves the reference data across boot. |
| 31 | Verify Wi-Fi transfer before and after reconnect and the selected USB transfer. |

Use pass or fail for executed checks and supply an evidence reference in evidence. Use blocked for a setup problem or not run for an unexecuted check and explain reason. Include user_impact for every non-passing result and related_issue when one exists.

- Exit 0 means all four rows report pass for this target.
- Exit 1 means at least one failure, blocked check, unexecuted check or missing row. A failure takes precedence in the summary. Both failed and pending lists remain visible.
- Exit 2 means the input cannot be evaluated. Fix the record and retry.

Resolve setup gaps and repeat affected checks. For a product failure, pause full RC testing until a fix or a documented decision to proceed with a known limitation. Preserve failed results even when risk is accepted.

The helper checks declarations and does not read evidence files or decide whether to proceed. Review the original observations and include the separate update, DisplayPort and Media Box scenarios in the full report. This entry summary excludes those three outcomes.
