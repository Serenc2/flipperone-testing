"""Synthetic quantities exercise the record format only. No hardware profiles."""
import json
from pathlib import Path
import runpy
import sys

import pytest

TOOL = runpy.run_path(str(Path(__file__).parents[3] / 'tools/check_pd_record.py'))
assess = TOOL['assess']


@pytest.fixture
def inputs():
    identity = dict(run='example', port='USB-C1', revision='board-a', build='rc-a',
                    mcu_firmware='mcu-a', boot_firmware='boot-a')
    sink = dict(contract='contract-in', load='load-a', vbus_mv=[1, 3], current_ma=[2, 4])
    source = dict(contract='contract-out', load='load-b', vbus_mv=[5, 7], current_ma=[6, 8])
    plan = dict(identity, sink=sink, source=source)
    first = dict(phase='sink', role='sink', contract='contract-in', load='load-a', vbus_mv=1,
                 current_ma=4, responsive=True, elapsed_ms=0, evidence='capture#1')
    samples = [first,
               dict(phase='battery', elapsed_ms=1, evidence='capture#2', on_battery=True,
                    source_disconnected=True, battery_ready=True, responsive=True),
               dict(first, phase='reconnect', elapsed_ms=2, evidence='capture#3', vbus_mv=3, current_ma=2),
               dict(phase='source', role='source', contract='contract-out', load='load-b',
                    vbus_mv=6, current_ma=7, elapsed_ms=3, evidence='capture#4')]
    return plan, dict(identity, samples=samples)


def test_preserves_the_observed_values_at_inclusive_limits(inputs):
    plan, record = inputs
    result = assess(plan, record)
    assert result['source_in_scope'] is True
    assert result['samples'] == record['samples']


def test_output_must_be_explicitly_excluded(inputs):
    plan, record = inputs
    record['samples'].pop()
    with pytest.raises(ValueError, match='count'):
        assess(plan, record)
    del plan['source']
    with pytest.raises(ValueError, match='source'):
        assess(plan, record)
    plan['source'] = None
    assert assess(plan, record)['source_in_scope'] is False


@pytest.mark.parametrize('field', ['revision', 'build', 'mcu_firmware', 'boot_firmware', 'run', 'port'])
def test_run_identity(inputs, field):
    plan, record = inputs
    record[field] = 'other'
    with pytest.raises(ValueError):
        assess(plan, record)


@pytest.mark.parametrize('i,key,value', [
    (0, 'role', 'source'), (0, 'contract', 'other'), (0, 'load', ''),
    (0, 'vbus_mv', 0), (0, 'current_ma', 5), (0, 'responsive', False),
    (1, 'battery_ready', False), (1, 'source_disconnected', False), (1, 'on_battery', False),
    (1, 'responsive', 1), (1, 'contract', 'stale'), (1, 'evidence', ' '),
    (0, 'source_disconnected', True), (2, 'source_disconnected', True),
    (2, 'responsive', False), (2, 'contract', 'contract-out'), (2, 'vbus_mv', 4),
    (2, 'current_ma', 1), (2, 'elapsed_ms', 1), (2, 'phase', 'sink'),
    (3, 'role', 'sink'), (3, 'contract', 'contract-in'), (3, 'load', 'load-a'),
    (3, 'current_ma', 5), (3, 'vbus_mv', 8), (3, 'evidence', None),
    (0, 'vbus_mv', True), (0, 'current_ma', float('nan')), (2, 'elapsed_ms', float('inf')),
])
def test_rejects_inconsistent_sample(inputs, i, key, value):
    plan, record = inputs
    record['samples'][i][key] = value
    with pytest.raises(ValueError):
        assess(plan, record)


@pytest.mark.parametrize('bounds', [None, [], [1], [3, 1], [1, True], [-1, 2], [0, float('inf')]])
def test_invalid_bounds(inputs, bounds):
    plan, record = inputs
    plan['sink']['vbus_mv'] = bounds
    with pytest.raises(ValueError, match='bounds'):
        assess(plan, record)


def test_cli_rejects_duplicate_evidence_keys(tmp_path, monkeypatch, capsys, inputs):
    plan, record = inputs
    a, b = tmp_path / 'plan.json', tmp_path / 'record.json'
    a.write_text(json.dumps(plan))
    b.write_text(json.dumps(record))
    monkeypatch.setattr(sys, 'argv', ['check_pd_record.py', str(a), str(b)])
    assert TOOL['main']() == 0
    assert json.loads(capsys.readouterr().out)['record_matches_plan'] is True
    b.write_text('{"samples":[],"samples":[]}')
    assert TOOL['main']() == 1
    assert json.loads(capsys.readouterr().out)['record_matches_plan'] is False
