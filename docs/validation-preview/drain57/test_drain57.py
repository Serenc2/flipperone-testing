import pytest

from drain57 import compare


def sample(i, pct):
    return dict(board_id="board-a", session_id="run-a", seq=i,
                elapsed_ms=i * 1000, power_supply=[
                    dict(name="bq28z620-0", type="Battery", present="1", capacity=pct),
                    dict(name="bq257xx-charger", type="USB", online="1"),
                    dict(name="tcpm-source-psy-2-0022", type="USB", online="1"),
                ])


@pytest.mark.parametrize("end,delta", [("0", -50), ("50", 0), ("100", 50)])
def test_endpoint_change_only(end, delta):
    assert compare([sample(0, "50"), sample(1, "48"), sample(2, end)], 1000) == {
        "result": "charger_online_at_samples", "samples": 3,
        "start_pct": 50, "end_pct": int(end), "delta_pp": delta,
    }


@pytest.mark.parametrize("change", [
    {"board_id": "board-b"}, {"session_id": "run-b"}, {"board_id": " "},
    {"session_id": None}, {"seq": 3}, {"seq": True}, {"elapsed_ms": 0},
    {"elapsed_ms": 1001}, {"elapsed_ms": -1}, {"elapsed_ms": 1.5},
    {"power_supply": None}, {"power_supply": [None]},
])
def test_invalid_or_interrupted_middle_sample(change):
    middle = sample(1, "49")
    middle.update(change)
    assert compare([sample(0, "50"), middle, sample(2, "48")], 1000) == {
        "result": "inconclusive"}


@pytest.mark.parametrize("value", ["101", "-1", "50.0", "", None, 50, True])
def test_bad_capacity(value):
    assert compare([sample(0, value), sample(1, "49")], 1000) == {"result": "inconclusive"}


@pytest.mark.parametrize("mutation", [
    lambda rows: rows.pop(1),  # TCPM alone is insufficient
    lambda rows: rows[1].update(online="0"),
    lambda rows: rows[1].pop("online"),
    lambda rows: rows[1].update(online=True),
    lambda rows: rows[0].update(present="0"),
    lambda rows: rows.append(rows[1]),
    lambda rows: rows.append(rows[0]),
])
def test_unusable_inventory(mutation):
    middle = sample(1, "49")
    mutation(middle["power_supply"])
    assert compare([sample(0, "50"), middle, sample(2, "48")], 1000) == {
        "result": "inconclusive"}


@pytest.mark.parametrize("samples", [[], [sample(0, "50")], [None, None]])
def test_insufficient_data(samples):
    assert compare(samples, 1000) == {"result": "inconclusive"}
