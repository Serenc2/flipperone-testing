"""Summarize the four RC entry checks without deciding whether to release."""
import argparse
import json
from pathlib import Path

from fone_testing.reporting.evidence import strict_json


SMOKE = ('28', '29', '30', '31')
ISSUES = 'https://github.com/flipperdevices/flipperone-testing/issues/'


def required(value, field):
    if (not isinstance(value, str) or '{{' in value or
            value.strip().lower() in ('', '-', '—', 'n/a', 'none', 'pending', 'tbd', 'todo', 'unknown')):
        raise ValueError(f'Missing {field}')
    return value.strip()


def summarize(record, candidate, revision):
    """Check one candidate and board. Never infer a pass from the absence of failures."""
    if not isinstance(record, dict):
        raise ValueError('Expected a record object')
    setup, cases = record.get('setup'), record.get('scenarios')
    if not isinstance(setup, dict) or not isinstance(cases, dict):
        raise ValueError('Expected setup and scenarios objects')
    target = {'candidate_build': required(candidate, 'candidate'), 'board_revision': required(revision, 'revision')}
    for field, expected in target.items():
        if required(setup.get(field), field) != expected:
            raise ValueError(f'Wrong setup {field}')

    rows, failed, pending = {}, [], []
    for number in SMOKE:
        case = cases.get(number)
        if case is None and number not in cases:
            pending.append(number)
            rows[number] = {'verdict': 'missing'}
            continue
        if not isinstance(case, dict) or case.get('issue') != ISSUES + number:
            raise ValueError(f'Invalid scenario #{number}')
        for field, expected in target.items():
            if required(case.get(field, expected), field) != expected:
                raise ValueError(f'Wrong {field} for #{number}')
        profile = required(case.get('boot_profile', setup.get('boot_profile')), f'profile for #{number}')
        verdict = case.get('verdict')
        if verdict not in ('pass', 'fail', 'blocked', 'not run'):
            raise ValueError(f'Unknown verdict for #{number}')
        row = {**target, 'boot_profile': profile, 'verdict': verdict, 'issue': case['issue']}
        if verdict in ('pass', 'fail'):
            row['evidence'] = required(case.get('evidence'), f'evidence for #{number}')
        else:
            row['reason'] = required(case.get('reason'), f'reason for #{number}')
            pending.append(number)
        if verdict == 'fail':
            failed.append(number)
        if verdict != 'pass':
            row['user_impact'] = required(case.get('user_impact'), f'impact for #{number}')
            if case.get('related_issue'):
                row['related_issue'] = required(case['related_issue'], f'issue for #{number}')
        rows[number] = row

    status = 'failed' if failed else 'pending' if pending else 'passed'
    return {**target, 'smoke': status, 'failed': failed, 'pending': pending, 'scenarios': rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record', type=Path)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args(argv)
    try:
        result = summarize(strict_json.loads(args.record.read_bytes()), args.candidate, args.revision)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return 0 if result['smoke'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
