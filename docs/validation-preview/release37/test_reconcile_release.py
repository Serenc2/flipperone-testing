import pytest
from reconcile_release import check

REPORT = """## 1. Summary

| Metric | Count |
| --- | ---: |
| Test variants across tested builds | 9 |
| Passed | 4 |
| Fixes verified | 1 |
| Test variants with no final result | 2 |

## 2. Test Results
<details>
<summary>B. Test Statistics</summary>

| Outcome | TestOps status | Variants |
| --- | --- | ---: |
| Passed | PASSED | 4 |
| Failed | FAILED | 1 |
| Execution error | BROKEN | 1 |
| Skipped | SKIPPED | 1 |
| No final result | — | 2 |
| **Total** | | **9** |

</details>
<details>
<summary>C. Release Changes and Verified Fixes</summary>

### Verified Fixes

| Issue | Retest result | Versions tested |
| --- | --- | --- |
| #1 | Retested | RC3 |

</details>
"""


@pytest.mark.parametrize('label',['Test variants','Test variants across both builds',
                                  'Test variants across tested builds'])
def test_consistent_report(label):
    counts=check(REPORT.replace('Test variants across tested builds',label))
    assert counts['Total']==9 and counts['Fixes verified']==1


@pytest.mark.parametrize('source,substitute',[
    ('Passed | 4','Passed | 5'),
    ('Fixes verified | 1','Fixes verified | 0'),
    ('with no final result | 2','with no final result | 1'),
    ('**9**','**8**'),
    ('FAILED | 1','FAILED | 2'),
    ('SKIPPED | 1','SKIPPED | -1'),
    ('BROKEN | 1','BROKEN | 1.5'),
    ('No final result | —','No final result | SKIPPED'),
    ('| Skipped | SKIPPED | 1 |',''),
    ('| Passed | 4 |','| Passed | 4 |\n| Passed | 4 |'),
    ('| Failed | FAILED | 1 |','| Failed | FAILED | 1 |\n| Failed | FAILED | 1 |'),
    ('Retested | RC3','Retested | '),
    ('Retested | RC3','Retested | {{build}}'),
    ('| #1 | Retested | RC3 |','| #1 | Retested | RC3 |\n| #1 | Retested | RC3 |'),
    ('### Verified Fixes','### Unverified'),
    ('TestOps status','Unexpected column'),
])
def test_mismatch(source,substitute):
    assert source in REPORT
    with pytest.raises(ValueError):
        check(REPORT.replace(source,substitute,1))


STATS = REPORT[REPORT.index('<details>'):REPORT.index('</details>') + len('</details>')]
OTHER = STATS.replace('FAILED | 1', 'FAILED | 0').replace('SKIPPED | 1', 'SKIPPED | 2')


@pytest.mark.parametrize('first,second', [
    (STATS, OTHER), (OTHER, STATS), (STATS, STATS),
    (STATS, OTHER.replace('B. Test Statistics', ' B. Test Statistics ')),
])
def test_repeated_statistics_section(first, second):
    with pytest.raises(ValueError, match='statistics'):
        check(REPORT.replace(STATS, first + '\n\n' + second))


def test_repeated_table_inside_statistics():
    table = OTHER[OTHER.index('| Outcome'):OTHER.index('</details>')]
    with pytest.raises(ValueError, match='statistics'):
        check(REPORT.replace('</details>', table + '</details>', 1))


def test_unrelated_details_do_not_contribute_counts():
    unrelated = OTHER.replace('B. Test Statistics', 'Archived run')
    text = REPORT.replace(STATS, '\n\n'.join([unrelated, STATS, unrelated]))
    assert check(text) == check(REPORT)
