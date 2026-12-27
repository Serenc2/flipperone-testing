"""Check aggregate arithmetic and the seven scenario records as separate evidence."""
import argparse
import hashlib
import json
from pathlib import Path

from rc_record import CHECKS, validate
from reconcile_release import check as check_totals


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError('Duplicate field in RC record')
        fields[key] = value
    return fields


def reconcile(report_bytes, record_bytes, *, candidate, revision):
    counts = check_totals(report_bytes.decode('utf-8-sig'))
    record = json.loads(record_bytes, object_pairs_hook=unique_fields)
    errors = validate(record)
    if errors:
        raise ValueError('; '.join(errors))
    setup = record['setup']
    if setup['candidate_build'] != candidate or setup['board_revision'] != revision:
        raise ValueError('RC record differs from the requested target')
    return {
        'report_sha256': hashlib.sha256(report_bytes).hexdigest(),
        'record_sha256': hashlib.sha256(record_bytes).hexdigest(),
        'report_counts': counts,
        'scenario_target': {'candidate_build': candidate, 'board_revision': revision},
        'scenario_verdicts': {n: record['scenarios'][n]['verdict'] for n in CHECKS},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('record', type=Path)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args(argv)
    try:
        result = reconcile(args.report.read_bytes(), args.record.read_bytes(),
                           candidate=args.candidate, revision=args.revision)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
