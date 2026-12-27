"""Compare recorded Linux power_supply snapshots for issue #57."""
import argparse
import json
from pathlib import Path


def capacity(rows):
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("name"), str)
        for row in rows
    ):
        raise ValueError("invalid power_supply inventory")
    battery, = [r for r in rows if r["name"] == "bq28z620-0"]
    charger, = [r for r in rows if r["name"] == "bq257xx-charger"]
    if charger["type"] != "USB" or charger["online"] != "1":
        raise ValueError("charger not observed online")
    if battery["type"] != "Battery" or battery["present"] != "1":
        raise ValueError("battery not observed present")
    value = battery["capacity"]
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        raise ValueError("invalid capacity")
    if int(value) > 100:
        raise ValueError("capacity out of range")
    return int(value)


def compare(samples, max_gap_ms):
    """Return endpoint change only if every recorded sample qualifies."""
    unknown = {"result": "inconclusive"}
    if type(max_gap_ms) is not int or max_gap_ms <= 0:
        return unknown
    if not isinstance(samples, list) or len(samples) < 2:
        return unknown
    try:
        for i, sample in enumerate(samples):
            identity = sample["board_id"], sample["session_id"]
            if any(not isinstance(v, str) or not v.strip() for v in identity):
                return unknown
            seq, now = sample["seq"], sample["elapsed_ms"]
            if any(type(n) is not int or n < 0 for n in (seq, now)):
                return unknown
            current = capacity(sample["power_supply"])
            if i == 0:
                first_id, start = identity, current
            elif (identity != first_id or seq != last_seq + 1
                  or not 0 < now - last_time <= max_gap_ms):
                return unknown
            last_seq, last_time = seq, now
    except (KeyError, TypeError, ValueError):
        return unknown
    return {"result": "charger_online_at_samples", "samples": len(samples),
            "start_pct": start, "end_pct": current, "delta_pp": current - start}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--max-gap-ms", type=int, required=True)
    args = parser.parse_args()
    try:
        data = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(compare(data, args.max_gap_ms)))
