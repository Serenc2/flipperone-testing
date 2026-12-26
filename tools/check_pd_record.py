"""Assess recorded USB-C1 observations against a separate, predeclared plan."""
import argparse
import json
import math
from pathlib import Path

from fone_testing.reporting.evidence import strict_json


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    return isinstance(value, str) and bool(value.strip())


def reading(value):
    return type(value) in (int, float) and value >= 0 and (type(value) is int or math.isfinite(value))


def profile(value, role):
    require(isinstance(value, dict), f'{role}: missing profile')
    for field in ('contract', 'load'):
        require(label(value.get(field)), f'{role}: missing {field}')
    for field in ('vbus_mv', 'current_ma'):
        bounds = value.get(field)
        require(isinstance(bounds, list) and len(bounds) == 2 and all(map(reading, bounds))
                and bounds[0] <= bounds[1], f'{role}: invalid {field} bounds')


def assess(plan, record):
    """Return the checked observations, rejecting incomplete or inconsistent inputs."""
    require(isinstance(plan, dict) and isinstance(record, dict), 'Expected two JSON objects')
    require(plan.get('port') == record.get('port') == 'USB-C1', 'Expected USB-C1')
    identity = {}
    for key in ('run', 'revision', 'build', 'mcu_firmware', 'boot_firmware'):
        require(label(plan.get(key)) and plan[key] == record.get(key), f'Missing or different {key}')
        identity[key] = plan[key]

    profile(plan.get('sink'), 'sink')
    require('source' in plan, 'Declare a source profile or explicitly exclude source with null')
    phases = ['sink', 'battery', 'reconnect']
    if plan['source'] is not None:
        profile(plan['source'], 'source')
        phases.append('source')

    samples = record.get('samples')
    require(isinstance(samples, list) and len(samples) == len(phases), 'Unexpected sample count')
    previous = -1
    checked = []
    for phase, row in zip(phases, samples, strict=True):
        require(isinstance(row, dict) and row.get('phase') == phase, f'Expected {phase} sample')
        instant = row.get('elapsed_ms')
        require(reading(instant) and instant > previous, f'{phase}: expected increasing elapsed_ms')
        previous = instant
        require(label(row.get('evidence')), f'{phase}: missing evidence')
        summary = dict(phase=phase, elapsed_ms=instant, evidence=row['evidence'])
        if phase != 'source':
            require(row.get('responsive') is True, f'{phase}: responsiveness not confirmed')
            summary['responsive'] = True
        if phase == 'battery':
            require(row.get('on_battery') is True and row.get('source_disconnected') is True
                    and row.get('battery_ready') is True, 'Battery interval not confirmed')
            require(row.get('contract') is None, 'Unexpected contract during disconnect')
            summary.update(on_battery=True, source_disconnected=True, battery_ready=True)
        else:
            role = 'sink' if phase == 'reconnect' else phase
            if role == 'sink':
                require(row.get('source_disconnected', False) is False,
                        f'{phase}: source reported disconnected during input')
            selected = plan[role]
            require(row.get('role') == role, f'{phase}: wrong DUT role')
            for key in ('contract', 'load'):
                require(row.get(key) == selected[key], f'{phase}: unexpected {key}')
            summary.update(role=role, contract=row['contract'], load=row['load'])
            for key in ('vbus_mv', 'current_ma'):
                low, high = selected[key]
                actual = row.get(key)
                require(reading(actual) and low <= actual <= high, f'{phase}: invalid or out-of-range {key}')
                summary[key] = actual
        checked.append(summary)
    return {**identity, 'port': 'USB-C1', 'record_matches_plan': True,
            'source_in_scope': plan['source'] is not None, 'samples': checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('record', type=Path)
    args = parser.parse_args()
    try:
        result = assess(strict_json.loads(args.plan.read_bytes()), strict_json.loads(args.record.read_bytes()))
    except (ValueError, OSError) as error:
        print(json.dumps({'record_matches_plan': False, 'reason': str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
