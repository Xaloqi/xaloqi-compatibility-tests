"""
tests/test_action_test_uses_cached_wheel.py -- every use of the Action in this
repo's workflows passes tester-wheel (#34).

Without it the Action installs xaloqi-tester from PyPI, and PyPI downloads are
how outside use of the Action is counted (KB ops/demand-signal.md, IDEA-085).
Our own test runs must not add to that count.

Run:  pytest tests/test_action_test_uses_cached_wheel.py -v
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _action_uses():
    for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        doc = yaml.safe_load(wf.read_text())
        for job_id, job in (doc.get("jobs") or {}).items():
            for i, step in enumerate(job.get("steps") or []):
                uses = str(step.get("uses", ""))
                if uses.startswith("./action-src") or "xaloqi-compatibility-tests" in uses:
                    yield f"{wf.name}:{job_id}:step{i}", step


def test_there_are_uses():
    assert list(_action_uses()), "no workflow uses the Action: the guard checks nothing"


def test_every_use_passes_tester_wheel():
    missing = [where for where, step in _action_uses()
               if not (step.get("with") or {}).get("tester-wheel")]
    assert not missing, f"Action used without tester-wheel (would install from PyPI): {missing}"
