from rc_record import template,validate,FIELDS,CHECKS
import pytest


@pytest.fixture
def example():
    record=template()
    record['setup']={k:'fixture-'+k for k in FIELDS}
    for i,case in record['scenarios'].items():
        case.update(verdict='pass',evidence='fixtures/'+i+'.log')
    return record


def test_example(example):
    assert not validate(example)


@pytest.mark.parametrize('field',FIELDS)
def test_missing_input(example,field):
    example['setup'][field]=' TBD '
    assert validate(example)==['Missing setup.'+field]


@pytest.mark.parametrize('i',list(CHECKS))
def test_missing_evidence(example,i):
    example['scenarios'][i]['evidence']=''
    assert validate(example)==['Evidence required #'+i]


def test_source_is_distinct(example):
    example['setup']['candidate_build']=example['setup']['source_build']
    assert validate(example)


def test_not_run_requires_both_reason_and_impact(example):
    case=example['scenarios']['35']
    case.update(verdict='not run',evidence='')
    assert len(validate(example))==2
    case.update(reason='No display',user_impact='Reconnect behavior unverified')
    assert not validate(example)


def test_missing_scenario(example):
    del example['scenarios']['36']
    assert validate(example)==['Missing or incorrect issue #36']


def test_failure_needs_evidence_and_impact(example):
    example['scenarios']['31'].update(verdict='fail',evidence='')
    assert len(validate(example))==2


@pytest.mark.parametrize('number', list(CHECKS))
@pytest.mark.parametrize('field', ['candidate_build', 'board_revision'])
def test_explicit_target_must_match_setup(example, number, field):
    example['scenarios'][number][field] = 'other-' + field
    assert validate(example) == [f'Mismatched {field} #{number}']


def test_matching_target_is_optional_and_preserves_existing_records(example):
    case = example['scenarios']['34']
    for field in ('candidate_build', 'board_revision'):
        case[field] = example['setup'][field]
    assert not validate(example)


def test_reject_mixed_update_evidence(example):
    example['scenarios']['34'].update(candidate_build='rc-old', board_revision='f1')
    assert validate(example) == ['Mismatched candidate_build #34', 'Mismatched board_revision #34']


@pytest.mark.parametrize('value', [None, ' ', True, 123])
def test_explicit_unknown_target_is_not_inherited(example, value):
    example['scenarios']['35']['candidate_build'] = value
    assert validate(example) == ['Mismatched candidate_build #35']


@pytest.mark.parametrize('verdict', ['pass', 'fail'])
@pytest.mark.parametrize('value', ['OK', '  oK ', 'ok'])
def test_media_box_acknowledgement_is_not_evidence(example, verdict, value):
    example['scenarios']['36'].update(verdict=verdict, evidence=value, user_impact='Audio missing')
    assert validate(example) == ['Evidence required #36']


@pytest.mark.parametrize('value', [
    'fixture-36', 'fixtures/36.log', './OK', 'https://example.invalid/run/36#playback',
    '[Playback](captures/36.mp4)',
])
def test_keep_evidence_reference_formats(example, value):
    example['scenarios']['36']['evidence'] = value
    assert validate(example) == []


@pytest.mark.parametrize('value', [None, False, '', '  ', 'TBD', '{{evidence}}'])
def test_missing_or_placeholder_media_evidence(example, value):
    example['scenarios']['36']['evidence'] = value
    assert validate(example) == ['Evidence required #36']


def test_blocked_playback_needs_a_reason_without_requiring_run_evidence(example):
    example['scenarios']['36'].update(verdict='blocked', evidence='', reason='Display unavailable',
                                       user_impact='Playback unverified')
    assert validate(example) == []


@pytest.mark.parametrize('target', ['/other/copy.bin', 'settings.other_key'])
def test_reject_conflicting_persistence_reference(example, target):
    example['scenarios']['30']['reference_data'] = target
    assert validate(example) == ['Mismatched reference_data #30']


def test_persistence_reference_can_be_inherited_or_repeated(example):
    case = example['scenarios']['30']
    assert 'reference_data' not in case
    assert validate(example) == []
    case['reference_data'] = example['setup']['reference_data']
    assert validate(example) == []


def test_other_scenario_reference_is_not_a_persistence_override(example):
    example['scenarios']['31']['reference_data'] = 'transfer.bin'
    assert validate(example) == []
