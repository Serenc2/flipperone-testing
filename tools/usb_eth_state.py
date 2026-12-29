#!/usr/bin/env python3
"""Read USB Ethernet state locally without changing roles or restarting services."""
import argparse
import json
import sys
from pathlib import Path


VALUES = {
    'role': ('device', 'host', 'none'),
    'gadget_bound': (True, False),
    'udc_state': ('not attached', 'attached', 'powered', 'reconnecting', 'unauthenticated',
                  'default', 'addressed', 'configured', 'suspended'),
    'current_speed': ('unknown', 'low-speed', 'full-speed', 'high-speed', 'wireless',
                      'super-speed', 'super-speed-plus'),
    'carrier': ('0', '1'),
}

LINK_SPEEDS = ('high-speed', 'super-speed', 'super-speed-plus')


def read(path):
    try:
        return path.read_text(encoding='ascii').strip()
    except (OSError, UnicodeError):
        return None


def matches(path, pattern):
    try:
        return list(path.glob(pattern))
    except OSError:
        return []


def observed(field, raw):
    value = raw.lower() if isinstance(raw, str) else raw
    return value if type(value) is type(VALUES[field][0]) and value in VALUES[field] else None


def snapshot(root=Path('/sys')):
    roles = matches(root / 'class/usb_role', '*/role')
    role = read(roles[0]) if len(roles) == 1 else None
    owners = [path.parents[2] for path in matches(root / 'kernel/config/usb_gadget', '*/functions/ncm.*/ifname')
              if read(path) == 'flipusb0']
    udc = read(owners[0] / 'UDC') if len(owners) == 1 else None
    if udc and (Path(udc).name != udc or udc in ('.', '..')):
        udc = None
    state = speed = None
    if udc:
        controller = root / 'class/udc' / udc
        state = read(controller / 'state')
        speed = read(controller / 'current_speed')
    return {'role': observed('role', role), 'gadget_bound': None if udc is None else bool(udc),
            'udc_state': observed('udc_state', state), 'current_speed': observed('current_speed', speed),
            'carrier': observed('carrier', read(root / 'class/net/flipusb0/carrier'))}


def normalize(data):
    if not isinstance(data, dict) or data.keys() != VALUES.keys():
        raise ValueError('Expected a standalone USB Ethernet snapshot')
    result = {}
    for key, value in data.items():
        if value is not None and observed(key, value) is None:
            raise ValueError('Invalid snapshot field: ' + key)
        result[key] = observed(key, value)
    return result


def load_snapshot(path):
    data = path.read_text(encoding='utf-8-sig')
    return normalize(json.loads(data, object_pairs_hook=unique_fields))


def missing_fields(before, after):
    return [key for key in VALUES if before[key] is None or after[key] is None]


def link_up(state):
    return (state['role'] == 'device' and state['gadget_bound'] is True
            and state['udc_state'] == 'configured' and state['current_speed'] in LINK_SPEEDS
            and state['carrier'] == '1')


def compare(before, after):
    before = normalize(before)
    after = normalize(after)
    missing = missing_fields(before, after)
    if missing:
        status = 'incomplete'
    elif link_up(after):
        status = 'link-up'
    else:
        status = 'link-down'
    return {'before': before, 'after': after,
            'changed': [key for key in VALUES if before[key] != after[key]],
            'missing': missing, 'status': status}


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate snapshot field')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, help='Compare with a previous standalone snapshot')
    args = parser.parse_args()
    result = snapshot()
    if args.before:
        try:
            result = compare(load_snapshot(args.before), result)
        except (OSError, ValueError):
            parser.error('Could not read a valid standalone snapshot')
        if result['missing']:
            print('usb_eth_state: missing values: ' + ', '.join(result['missing']),
                  file=sys.stderr)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
