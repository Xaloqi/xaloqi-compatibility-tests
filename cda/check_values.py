#!/usr/bin/env python3
"""Compare the CDA's answers with the values worked out from the pinned EDS.

Usage: check_values.py <expected.json> <sovd dir>              compare, exit 1 on any mismatch
       check_values.py --self-test <expected.json> <sovd dir>  fail-first: change each expected
                                                              value in turn, every change must fail

expected.json comes from expected_values.py, the sovd dir from fetch_sovd.sh.
Checks:
- each DID read: HTTP 200, and its decoded "data" object equals ours exactly
  (our value under our key, and the echoed DID);
- GET /faults: HTTP 200, exactly our DTC codes, each with our text and every
  status bit plus the mask the ECU sends.
Nothing else in a fault is compared (severity, scope): compat#29 asks for the
texts and the status only.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path


def load(sovd: Path, name: str):
    code = (sovd / f"{name}.http").read_text().strip()
    body = (sovd / f"{name}.json").read_text()
    try:
        return code, json.loads(body)
    except json.JSONDecodeError:
        return code, body


def same(a, b) -> bool:
    """Equal JSON values; numbers compared as numbers (-40 == -40.0), bools not as numbers."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def check(expected: dict, sovd: Path) -> list[str]:
    """One line per failure; empty when everything matches."""
    fails = []
    for d in expected["data"]:
        code, body = load(sovd, d["path"].replace("/", "_"))
        got = body.get("data") if isinstance(body, dict) else None
        if code != "200" or not same(got, d["decoded"]):
            fails.append(f"DID {d['did']} ({d['name']}) GET {d['path']}: HTTP {code}, "
                         f"data {json.dumps(got)}; expected {json.dumps(d['decoded'])}")

    code, body = load(sovd, "faults")
    items = body.get("items", []) if isinstance(body, dict) else []
    by_code = {i.get("code"): i for i in items}
    want = {f["code"] for f in expected["faults"]}
    if code != "200" or set(by_code) != want or len(items) != len(want):
        fails.append(f"GET faults: HTTP {code}, codes {[i.get('code') for i in items]}; expected {sorted(want)}")
    for f in expected["faults"]:
        item = by_code.get(f["code"])
        if item is None:
            continue
        if item.get("fault_name") != f["fault_name"]:
            fails.append(f"fault {f['code']}: text {item.get('fault_name')!r}; expected {f['fault_name']!r}")
        if not same(item.get("status"), f["status"]):
            fails.append(f"fault {f['code']}: status {json.dumps(item.get('status'))}; "
                         f"expected {json.dumps(f['status'])}")
    return fails


def wrong(v):
    """A value that differs from v and has the same JSON type."""
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)):
        return v + 1
    return v + "X"


def mutations(expected: dict):
    """(label, expected copy with exactly one expected value changed)."""
    for i, d in enumerate(expected["data"]):
        for k in d["decoded"]:
            e = copy.deepcopy(expected)
            e["data"][i]["decoded"][k] = wrong(d["decoded"][k])
            yield f"DID {d['did']} {k}", e
    for i, f in enumerate(expected["faults"]):
        for k in ("code", "fault_name"):
            e = copy.deepcopy(expected)
            e["faults"][i][k] = wrong(f[k])
            yield f"fault {f['code']} {k}", e
        for k in f["status"]:
            e = copy.deepcopy(expected)
            e["faults"][i]["status"][k] = wrong(f["status"][k])
            yield f"fault {f['code']} status.{k}", e
    e = copy.deepcopy(expected)
    e["faults"].pop()
    yield "one DTC fewer expected", e


def main() -> int:
    args = sys.argv[1:]
    self_test = args[:1] == ["--self-test"]
    if self_test:
        args = args[1:]
    if len(args) != 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    expected = json.loads(Path(args[0]).read_text())
    sovd = Path(args[1])

    if not self_test:
        fails = check(expected, sovd)
        for d in expected["data"]:
            print(f"DID {d['did']} {d['name']}: expect {json.dumps(d['decoded'])} (raw {d['raw']}, {d['source']})")
        for f in expected["faults"]:
            print(f"fault {f['code']} {f['fault_name']!r}: expect status mask {f['status']['mask']}")
        for line in fails:
            print(f"::error title=CDA value mismatch::{line}")
        print(f"{'FAIL' if fails else 'PASS'}: {len(fails)} mismatch(es)")
        return 1 if fails else 0

    if check(expected, sovd):
        print("::error::self-test needs a passing comparison first")
        return 1
    missed = []
    n = 0
    for label, e in mutations(expected):
        n += 1
        if not check(e, sovd):
            missed.append(label)
    for label in missed:
        print(f"::error title=fail-first::a wrong expected value passed: {label}")
    print(f"fail-first: {n - len(missed)}/{n} single wrong expected values fail the check")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
