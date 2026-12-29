#!/usr/bin/env python3
"""Capture first-return and reconnect USB Ethernet attempts against one baseline without changing the link."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

try:
    from tools import usb_eth_state as usb
except ImportError:
    import usb_eth_state as usb


ATTEMPTS = ('first-return', 'reconnect')


def timestamp():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def parse_elapsed(text):
    text = text.strip()
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        raise ValueError('elapsed seconds must be a whole number') from None
    if value < 0:
        raise ValueError('elapsed seconds must not be negative')
    return value


def parse_host(text):
    text = text.strip().lower()
    if text in ('', 'unknown', 'not recorded'):
        return None
    if text in ('y', 'yes', 'ja'):
        return True
    if text in ('n', 'no', 'nein'):
        return False
    raise ValueError('host connectivity must be yes or no')


def ask(input_fn, prompt, parse):
    while True:
        try:
            return parse(input_fn(prompt))
        except ValueError as error:
            print(str(error) + '.')


def build_result(attempt, before, after, elapsed_seconds, host_connected, captured_at):
    return {
        'attempt': attempt,
        'captured_at': captured_at,
        'elapsed_seconds': elapsed_seconds,
        'host_connected': host_connected,
        'comparison': usb.compare(before, after),
    }


def summarize(result):
    comparison = result['comparison']
    elapsed = result['elapsed_seconds']
    host = result['host_connected']
    lines = [
        result['attempt'],
        'elapsed seconds: ' + ('not recorded' if elapsed is None else str(elapsed)),
        'host connected: ' + ('not recorded' if host is None else ('yes' if host else 'no')),
        'device link: ' + comparison['status'],
        'changed: ' + (', '.join(comparison['changed']) or 'none'),
        'missing values: ' + (', '.join(comparison['missing']) or 'none'),
    ]
    for label in ('before', 'after'):
        state = comparison[label]
        values = ', '.join(
            key + '=' + ('missing' if state[key] is None else str(state[key]))
            for key in usb.VALUES
        )
        lines.append(label + ': ' + values)
    if comparison['missing']:
        lines.append('warning: missing readings; do not count this attempt as recovery')
    if elapsed is None:
        lines.append('warning: elapsed time not recorded')
    if host is None:
        lines.append('warning: host connectivity not recorded')
    return '\n'.join(lines)


def write_result(path, result):
    path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


def run(baseline_path, out_dir, input_fn=input, snapshot_root=Path('/sys'), now=timestamp):
    baseline = usb.load_snapshot(baseline_path)
    out_dir = Path(out_dir)
    if baseline_missing := [key for key in usb.VALUES if baseline[key] is None]:
        print('baseline missing values: ' + ', '.join(baseline_missing))
        print('warning: baseline is incomplete; comparisons will be incomplete')
    input_fn('Move the cable from USB-C1 to the monitor. '
             'Wait until the monitor and its USB hub appear, then press Enter. ')
    results = []
    for attempt in ATTEMPTS:
        if attempt == 'first-return':
            prompt = 'Move the cable back to the computer once. Press Enter to capture first-return. '
            elapsed_prompt = 'Elapsed seconds from moving the cable back to this snapshot (blank if not recorded): '
        else:
            prompt = 'Reconnect the cable at the computer once (workaround reconnect). Press Enter to capture reconnect. '
            elapsed_prompt = 'Elapsed seconds from reconnecting to this snapshot (blank if not recorded): '
        input_fn(prompt)
        after = usb.snapshot(snapshot_root)
        captured_at = now()
        elapsed = ask(input_fn, elapsed_prompt, parse_elapsed)
        host = ask(input_fn, 'Does USB Ethernet work on the computer now? '
                             '[yes/no, blank if not recorded]: ', parse_host)
        result = build_result(attempt, baseline, after, elapsed, host, captured_at)
        path = out_dir / (attempt + '.json')
        write_result(path, result)
        print(summarize(result))
        print('wrote: ' + str(path))
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=Path('before.json'),
                        help='Standalone baseline snapshot used for both attempts')
    parser.add_argument('--out', type=Path, default=Path('.'),
                        help='Directory for first-return.json and reconnect.json')
    args = parser.parse_args()
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        run(args.baseline, args.out)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
