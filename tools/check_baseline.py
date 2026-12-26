"""Check the proposed baseline against pytest collection without running device tests.

From the fork root, run
python -m pytest -p tools.check_baseline --collect-only -q tests/mcu tests/linux tests/flipctl tests/e2e

The proposal links to a pinned upstream snapshot. Match the path and pytest
name, including parameter IDs. Line numbers can drift in the working tree.
A source link proves selection only. It cannot verify an automated run.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re

import pytest


DOCUMENT = Path('docs/component-baseline-proposal.md')
REPO = r'https://github\.com/flipperdevices/flipperone-testing/'
ISSUE = re.compile(r'\[#(\d+)\]\(' + REPO + r'issues/\1\)')
TEST = re.compile(r'\[`([^`]+)`\]\(' + REPO + r'blob/([0-9a-f]{40})/(tests/[^#]+)#L[1-9]\d*\)')


def check(text, items):
    """Return the number of selected checks and the subset with matching nodes."""
    catalog = defaultdict(list)
    components = set()
    for item in items:
        metadata = {}
        for mark in reversed(list(item.iter_markers('fone_metadata'))):
            metadata.update(mark.kwargs)
        if not metadata.get('component') or not metadata.get('level'):
            raise ValueError(f'Missing baseline metadata for {item.nodeid}')
        path = item.nodeid.partition('::')[0]
        catalog[path, item.name].append((metadata['component'], metadata['level']))
        components.add(metadata['component'])

    revision = re.search(REPO + r'tree/([0-9a-f]{40})\)', text)
    if not revision or '## Checks\n' not in text:
        raise ValueError('Missing source revision or Checks section')
    counts, targets, selected = Counter(), set(), set()
    rows = text.split('## Checks\n', 1)[1].strip().splitlines()
    heading = '| Component | Target | Level | Expected result | Status | Equipment | Evidence or work |'
    if len(rows) < 3 or rows[0] != heading or not re.fullmatch(r'(?:\|:?-{3,}:?){7}\|', rows[1]):
        raise ValueError('Expected a seven-column Checks table')
    for line in rows[2:]:
        if not line.startswith('|') or not line.endswith('|'):
            raise ValueError(f'Invalid baseline row: {line}')
        fields = [field.strip() for field in line.split('|')[1:-1]]
        if len(fields) != 7 or not all(fields):
            raise ValueError(f'Incomplete baseline row: {line}')
        component, target, level, _, status, _, links = fields
        counts[component] += 1
        if (component, target) in targets:
            raise ValueError(f'Duplicate target: {component} / {target}')
        targets.add((component, target))
        issue, _, reference = links.partition(' ')
        if not ISSUE.fullmatch(issue):
            raise ValueError(f'Invalid work item for {target}')
        if status in ('needs a test', 'blocked by setup'):
            if reference:
                raise ValueError(f'Unexpected source for proposed check: {target}')
            continue
        if status != 'needs a run':
            raise ValueError(f'Unsupported proposal status for {target}: {status}')
        match = TEST.fullmatch(reference)
        if not match or match[2] != revision[1]:
            raise ValueError(f'Missing or inconsistent test link for {target}')
        key = match[3], match[1]
        if key in selected:
            raise ValueError(f'Duplicate selection: {key}')
        if catalog.get(key) != [(component, level)]:
            raise ValueError(f'Review missing, ambiguous or changed test for {target}: {key}')
        selected.add(key)

    if set(counts) != components:
        raise ValueError(f'Component mismatch: {sorted(set(counts) ^ components)}')
    for component, count in counts.items():
        if count > 3:
            raise ValueError(f'{component} has {count} checks, expected one to three')
    return sum(counts.values()), len(selected)


def pytest_collection_finish(session):
    if not session.config.option.collectonly:
        raise pytest.UsageError('Use --collect-only to check the baseline proposal')
    if session.testsfailed:
        return
    try:
        counts = check((session.config.rootpath / DOCUMENT).read_text(encoding='utf-8'), session.items)
    except (OSError, ValueError) as error:
        raise pytest.UsageError(str(error)) from error
    reporter = session.config.pluginmanager.get_plugin('terminalreporter')
    if reporter:
        reporter.write_line('Baseline: %d checks, %d matched selections' % counts)
