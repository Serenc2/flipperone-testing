"""Reconcile the Markdown tables specified in docs/release/report.md."""
import argparse
import json
from pathlib import Path
import re

LABELS = {'Passed':'PASSED', 'Failed':'FAILED', 'Execution error':'BROKEN',
          'Skipped':'SKIPPED', 'No final result':'—', 'Total':''}


def tables(source):
    rows = []
    for line in [*source.splitlines(), '']:
        text = line.strip()
        if text.startswith('|') and text.endswith('|'):
            rows.append([s.strip().strip('*') for s in re.split(r'(?<!\\)\|',text[1:-1])])
        else:
            if len(rows)>=2 and all(re.fullmatch(r':?-{3,}:?', x) for x in rows[1]):
                yield rows[0],rows[2:]
            rows=[]


def one_table(source, first):
    selected=[rows for header,rows in tables(source) if header[0]==first]
    if len(selected)!=1:
        raise ValueError(f'Expected exactly one {first} table')
    return selected[0]


def number(label,value):
    if not re.fullmatch(r'[0-9]+',value):
        raise ValueError(f'{label} must be a nonnegative integer')
    return int(value)


def section(text, start, end):
    a=re.search(start,text,re.M)
    if not a:
        raise ValueError(f'Missing section {start}')
    rest=text[a.end():]
    b=re.search(end,rest,re.M)
    if not b:
        raise ValueError(f'Missing section end {end}')
    return rest[:b.start()]


def check(text):
    metrics=one_table(section(text,r'^## 1\. Summary\s*$',r'^## 2\.'),'Metric')
    summary={}
    for name,value in metrics:
        if name in ('Test variants','Test variants across both builds','Test variants across tested builds'):
            name='Total'
        if name=='Test variants with no final result':
            name='No final result'
        if name in summary:
            raise ValueError(f'Duplicate summary metric {name}')
        summary[name]=number(name,value)
    heading=r'<summary>\s*B\. Test Statistics\s*</summary>'
    if len(re.findall(heading,text)) != 1:
        raise ValueError('Expected exactly one statistics section')
    stats=section(text,heading,r'</details>')
    candidates=[rows for header,rows in tables(stats) if header==["Outcome","TestOps status","Variants"]]
    if len(candidates)!=1:
        raise ValueError('Expected one statistics table')
    counts={}
    for label,status,value in candidates[0]:
        if label not in LABELS or label in counts or status!=LABELS[label]:
            raise ValueError(f'Unknown, duplicate or mislabeled result {label}')
        counts[label]=number(label,value)
    if counts.keys()!=LABELS.keys():
        raise ValueError('Incomplete statistics')
    if sum(v for k,v in counts.items() if k!='Total')!=counts['Total']:
        raise ValueError('Outcome counts do not add up to Total')
    fixes=one_table(section(text,r'^### Verified Fixes\s*$',r'^### |</details>'),'Issue')
    seen=set()
    for issue,result,build in fixes:
        key=(issue,result,build)
        if not all(key) or key in seen or any('{{' in value for value in key):
            raise ValueError('Duplicate or incomplete fix evidence')
        seen.add(key)
    expected={k:counts[k] for k in ['Total','Passed','No final result']}
    expected['Fixes verified']=len(seen)
    for k,v in expected.items():
        if summary.get(k)!=v:
            raise ValueError(f'Summary mismatch for {k}, expected {v}')
    return {**counts,'Fixes verified':len(seen)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    try:
        print(json.dumps(check(args.report.read_text(encoding='utf-8-sig')),indent=2))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
