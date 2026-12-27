"""The same valid aggregate fixture is used in all scenario-drift cases."""
import json

import pytest

from check_scenarios import main, reconcile
from rc_record import FIELDS, template
from reconcile_release import check
from test_reconcile_release import REPORT

REQUIRED = ('28', '29', '30', '31', '34', '35', '36')


@pytest.fixture
def record():
    assert check(REPORT)['Total'] == 9
    data = template()
    data['setup'] = {key: 'sample-' + key for key in FIELDS}
    data['setup'].update(candidate_build='rc-42', board_revision='f2')
    for n, case in data['scenarios'].items():
        case.update(verdict='pass', evidence='logs/' + n + '.txt')
    return data


def verify(data):
    return reconcile(REPORT.encode(), json.dumps(data).encode(), candidate='rc-42', revision='f2')


@pytest.mark.parametrize('n', REQUIRED)
def test_missing_scenario_with_correct_totals(record, n):
    del record['scenarios'][n]
    with pytest.raises(ValueError, match='incorrect issue #' + n):
        verify(record)


@pytest.mark.parametrize('n', REQUIRED)
def test_wrong_issue_with_correct_totals(record, n):
    record['scenarios'][n]['issue'] = 'https://github.com/flipperdevices/flipperone-testing/issues/99'
    with pytest.raises(ValueError, match='incorrect issue #' + n):
        verify(record)


@pytest.mark.parametrize('field', ['candidate_build', 'board_revision'])
def test_wrong_target_with_correct_totals(record, field):
    record['setup'][field] = 'another'
    with pytest.raises(ValueError, match='requested target'):
        verify(record)


def test_incorrect_row_target_with_correct_totals(record):
    record['scenarios']['34']['candidate_build'] = 'other'
    with pytest.raises(ValueError, match='Mismatched candidate_build #34'):
        verify(record)


def test_missing_evidence_with_correct_totals(record):
    record['scenarios']['36']['evidence'] = 'OK'
    with pytest.raises(ValueError, match='Evidence required #36'):
        verify(record)


def test_aggregate_error_cannot_be_hidden_by_seven_rows(record):
    with pytest.raises(ValueError, match='add up'):
        reconcile(REPORT.replace('**9**', '**8**').encode(), json.dumps(record).encode(),
                  candidate='rc-42', revision='f2')


def test_incomplete_or_failed_runs_remain_visible(record):
    record['scenarios']['30'].update(verdict='fail', user_impact='Data lost')
    record['scenarios']['35'].update(verdict='blocked', evidence='', reason='No monitor',
                                    user_impact='Reconnect not tested')
    record['scenarios']['36'].update(verdict='not run', evidence='', reason='No display',
                                    user_impact='Audio and video not tested')
    result = verify(record)
    assert result['report_counts']['Total'] == 9
    assert result['scenario_verdicts'] == dict(zip(REQUIRED, [
        'pass', 'pass', 'fail', 'pass', 'pass', 'blocked', 'not run']))
    assert 'decision' not in result and 'approved' not in result


def test_duplicate_key_is_not_silently_replaced(tmp_path, record, capsys):
    report, sidecar = tmp_path/'report.md', tmp_path/'record.json'
    report.write_bytes(REPORT.encode())
    sidecar.write_text(json.dumps(record).replace('"28":', '"28": {}, "28":', 1))
    with pytest.raises(SystemExit) as exc:
        main([str(report), str(sidecar), '--candidate', 'rc-42', '--revision', 'f2'])
    assert exc.value.code == 2
    assert capsys.readouterr().out == ''
