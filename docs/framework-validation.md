# Flipper One framework validation

Poseidon · [Tested revision](https://github.com/Serenc2/flipperone-testing/commit/baa76c8b65009e19bb66333d90d813a5326ef5e3) · [Upstream base](https://github.com/flipperdevices/flipperone-testing/commit/0b27892956fa03b54159e42849b09448e4cb9d95)

The full framework run on a Raspberry Pi 4 Model B passed **708 tests and 97 subtests** in 134.57 seconds, with no skips. The suite retained all 614 original cases and added 94. The Pi ran Debian 13 ARM64 with Python 3.13.5, pytest 9.2.0 and Debian sshpass 1.10-0.1+b1. No Flipper One board was attached.

## Ethernet measurement validation

An iperf3 summary can pass a positive traffic check with a JSON boolean or an overflowing number. Python compares true like 1 and decodes 1e999 as infinity. The [focused change](https://github.com/Serenc2/flipperone-testing/commit/2644b748962e814158ac159cb84322f613c5ca79) checks for finite numeric values on both endpoints before evaluating the existing limits.

Of 24 synthetic cases, 7 passed against the original helper. Eleven invalid summaries were accepted and six produced a TypeError. All 24 passed after the fix. These fixtures exercise the parser and verdict logic. They do not establish how often such data occurs on a device.

## Other findings

- **Reporting.** The original long-text test exceeded its two-second limit in three isolated runs. On a 180,000-character hyphenated sample the median of three calls dropped from 2.847 s to 0.114 s. The prefilter skips assignment patterns only when the text contains no relevant key. Future assignment rules must keep that prefilter in sync.
- **Process cleanup.** The first combined run had 707 passes and one intermittent failure. The simulated SSH child was still visible immediately after wrapper cancellation. The failure reproduced twice in five isolated runs on the original source. A test-only adjustment allows up to 500 ms for the child to disappear within the original four-second deadline. All ten isolated retries passed.
- **Network and storage.** Linux loopback tests cover interrupted uploads and acknowledgements. Synthetic observations exercise route selection, retained file identity and cleanup. Loopback does not exercise physical link loss.
- **MCU and peripherals.** Synthetic responses cover heap and stack limits, application state, input events, indicators, audio nodes and display modes. Physical behavior remains unverified.

## Reproduce

From the tested checkout with the [project dependencies](automation/setup.md) and sshpass available on Linux, run the following commands.

```sh
python -m pytest -q tests/framework/transport/test_iperf_measurements.py
python -m pytest -q tests/framework --junitxml=framework.xml
```

The [proposed component baseline](component-baseline-proposal.md) maps 52 checks across 24 components. The 128 collected product cases were listed without execution. No release decision or hardware qualification is implied.
