# Router forwarding evidence preview

[Issue #25](https://github.com/flipperdevices/flipperone-testing/issues/25) asks for evidence of forwarding. The [existing access point test](https://github.com/flipperdevices/flipperone-testing/blob/0b27892956fa03b54159e42849b09448e4cb9d95/tests/linux/networking/links/test_functional_links.py#L105) terminates its exchange on the device. That can succeed even if traffic never reaches another network.

## Reproduce offline

From this folder, use Python 3.12 and an environment with pytest 9.2.0 installed. No upstream checkout, additional plugins or network connection is needed. Leave Python assertions enabled.

```sh
python -B -m pytest -q -p no:cacheprovider --disable-plugin-autoload
```

Windows PC, Python 3.12.16 and pytest 9.2.0. All 117 synthetic cases passed. A Raspberry Pi 4 was available but was not used. No physical Flipper One, access point or live packets were involved.

## What the checks cover

- **52 forwarding tests.** A station must reach an independent wired receiver through the DUT. During the simulated outage, the receiver must remain ready with zero traffic and a local exchange must still succeed. Restoration requires fresh payloads. Routed and NAT source expectations differ. The standalone code mirrors the upstream Linux peer and 256 KiB payload conventions, with explicit integer byte counts.
- **65 chronology tests.** A separate trusted run ID and phase nonces bind controller events to the plan. The outage and local exchanges may overlap or occur in either order inside the confirmed interruption. Missing evidence is unverified. A replay with an unchanged trusted plan cannot be distinguished.

## Required hardware validation

Use an actual Flipper One running the Router profile, one reserved Wi-Fi station, a separate wired receiver and an independent controller. Record the board, build, band and routing policy. Verify association and DHCP, separate the two data subnets from management traffic, and exclude alternate paths. Have the controller issue fresh nonces, capture the receiver source and ingress, and record exchange boundaries and confirmed link transitions in one ordered log. Verify both payload directions before and after a controlled interruption and the local control during it.

These helpers check supplied records. The example fixtures are synthetic and cannot establish physical forwarding. A live collector and comparable evidence from the target remain necessary.
