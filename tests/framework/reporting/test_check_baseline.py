"""A pinned source link is a selection, never a product execution record."""
from types import SimpleNamespace

import pytest

from tools.check_baseline import check


ROOT = 'https://github.com/flipperdevices/flipperone-testing'
REV = 'a' * 40
WORK = f'[#20]({ROOT}/issues/20)'
NODE = f'[`test_transfer[forward]`]({ROOT}/blob/{REV}/tests/linux/test_link.py#L12)'
TEXT = f"""[Source]({ROOT}/tree/{REV})
## Checks

| Component | Target | Level | Expected result | Status | Equipment | Evidence or work |
|---|---|---|---|---|---|---|
| Ethernet | Forward | Integration | Bytes received | needs a run | Host | {WORK} {NODE} |
| Ethernet | Recovery | Integration | Link returns | needs a test | Switch | {WORK} |
| Ethernet | External | Integration | Traffic | blocked by setup | Peer | {WORK} |
"""


def item(component='Ethernet', name='test_transfer[forward]'):
    def markers(kind):
        assert kind == 'fone_metadata'
        return [SimpleNamespace(kwargs={'component': component}),
                SimpleNamespace(kwargs={'component': 'Default', 'level': 'Integration'})]
    return SimpleNamespace(nodeid=f'tests/linux/test_link.py::TestTraffic::{name}',
                           name=name, iter_markers=markers)


def test_exact_parameter_and_inherited_level():
    assert check(TEXT, [item(), item(name='test_transfer[reverse]')]) == (3, 1)


@pytest.mark.parametrize('old,new', [
    ('[forward]', '[reverse]'),
    ('test_link.py', 'moved.py'),
    ('Forward | Integration', 'Forward | Component'),
    ('needs a run', 'automated run verified'),
    ('/issues/20', '/issues/21'),
    ('/blob/' + REV, '/blob/' + 'b' * 40),
    ('Switch', ''),
    ('Recovery', 'Forward'),
    ('| Component |', '| Other |'),
    (NODE, ''),
])
def test_stale_or_incomplete_row(old, new):
    assert old in TEXT
    with pytest.raises(ValueError):
        check(TEXT.replace(old, new), [item()])


def test_ambiguous_source_link():
    with pytest.raises(ValueError, match='ambiguous'):
        check(TEXT, [item(), item()])


def test_new_component_requires_selection():
    with pytest.raises(ValueError, match='Bluetooth'):
        check(TEXT, [item(), item('Bluetooth', 'test_radio')])


def test_limit_three_checks_per_component():
    with pytest.raises(ValueError, match='one to three'):
        check(TEXT + TEXT.splitlines()[-1].replace('External', 'Another'), [item()])


def test_same_node_cannot_count_twice():
    row = next(line for line in TEXT.splitlines() if NODE in line)
    with pytest.raises(ValueError, match='Duplicate selection'):
        check(TEXT + row.replace('Forward', 'Another'), [item()])
