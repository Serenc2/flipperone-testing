"""RC smoke status keeps product failures and incomplete checks visible together."""
import json

import pytest

from tools.rc_smoke import main, summarize


@pytest.fixture
def record():
    return {
        'setup': {'candidate_build': 'rc-42', 'board_revision': 'f2', 'boot_profile': 'Desktop'},
        'scenarios': {n: {'issue': 'https://github.com/flipperdevices/flipperone-testing/issues/' + n,
                          'verdict': 'pass', 'evidence': f'logs/{n}.txt'}
                      for n in ('28', '29', '30', '31')},
    }


def test_entry_scope_and_profile(record):
    record['scenarios']['34'] = {'verdict': 'fail'}
    record['scenarios']['31']['boot_profile'] = 'Router'
    result = summarize(record, 'rc-42', 'f2')
    assert result['smoke'] == 'passed'
    assert set(result['scenarios']) == {'28', '29', '30', '31'}
    assert result['scenarios']['31']['boot_profile'] == 'Router'
    assert result['scenarios']['28']['boot_profile'] == 'Desktop'


@pytest.mark.parametrize('number', ['28', '29', '30', '31'])
def test_missing_scenario_never_passes(record, number):
    del record['scenarios'][number]
    result = summarize(record, 'rc-42', 'f2')
    assert result['smoke'] == 'pending'
    assert result['pending'] == [number]


@pytest.mark.parametrize('verdict', ['blocked', 'not run'])
def test_setup_is_pending_even_if_other_checks_pass(record, verdict):
    record['scenarios']['30'].update(verdict=verdict, reason='No battery', user_impact='Unverified boot')
    assert summarize(record, 'rc-42', 'f2')['smoke'] == 'pending'


def test_recorded_decision_cannot_rewrite_failed_or_blocked_results(record):
    record['decision'] = 'proceed'
    record['scenarios']['30'].update(verdict='fail', user_impact='Data lost', related_issue='tracker/123')
    record['scenarios']['31'].update(verdict='blocked', reason='No cable', user_impact='Transfer untested')
    result = summarize(record, 'rc-42', 'f2')
    assert result['smoke'] == 'failed'
    assert result['failed'] == ['30'] and result['pending'] == ['31']
    assert result['scenarios']['30']['related_issue'] == 'tracker/123'
    assert result['scenarios']['31']['reason'] == 'No cable'


@pytest.mark.parametrize('field,value', [
    ('candidate_build', 'rc-41'), ('board_revision', 'f1'), ('boot_profile', ''),
    ('issue', 'unrelated'), ('verdict', 'skipped'), ('evidence', None),
    ('evidence', ' TBD '), ('evidence', '{{link}}'), ('evidence', False),
])
def test_reject_invalid_rows(record, field, value):
    record['scenarios']['29'][field] = value
    with pytest.raises(ValueError):
        summarize(record, 'rc-42', 'f2')


@pytest.mark.parametrize('candidate,board', [('rc-41', 'f2'), ('rc-42', 'f1')])
def test_wrong_target(record, candidate, board):
    with pytest.raises(ValueError):
        summarize(record, candidate, board)


def test_cli_distinguishes_invalid_json_from_incomplete_smoke(tmp_path, record, capsys):
    path = tmp_path / 'results.json'
    args = [str(path), '--candidate', 'rc-42', '--revision', 'f2']
    path.write_text(json.dumps(record))
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)['smoke'] == 'passed'
    record['scenarios'].clear()
    path.write_text(json.dumps(record))
    assert main(args) == 1
    assert json.loads(capsys.readouterr().out)['smoke'] == 'pending'
    path.write_text('{"setup": {}, "setup": {}}')
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2
    assert capsys.readouterr().out == ''
