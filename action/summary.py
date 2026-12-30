#!/usr/bin/env python3
"""summary.py: one line per part of the Action, to the job summary and to the
`summary` output. Reads what the earlier steps left in $XA_OUT; a part with no
log did not run. Reports what ran and what passed, nothing more."""
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

out = Path(os.environ.get("XA_OUT") or "/nonexistent")


def read(name: str) -> str:
    p = out / name
    return p.read_text(errors="replace") if p.is_file() else ""


lines = []

v = read("validate.log")
problems = [l.strip() for l in v.splitlines() if l.startswith("  ")]
if not v:
    lines.append("1. Validate: did not run")
elif "FAIL" in v:
    lines.append("1. Validate: FAIL: " + ("; ".join(problems) or "see the log"))
else:
    lines.append("1. Validate: OK (" + ", ".join(
        m.group(1) for m in re.finditer(r"OK: (structure \(\d+ DIDs\))", v)) + ")")

junit = out / "campaign" / "junit.xml"
if junit.is_file():
    suites = ET.parse(junit).getroot().iter("testsuite")
    t = f = e = s = 0
    for x in suites:
        t += int(x.get("tests", 0)); f += int(x.get("failures", 0))
        e += int(x.get("errors", 0)); s += int(x.get("skipped", 0))
    lines.append(f"2. Campaign on the simulator: {t} steps, {t - f - e - s} passed, {f + e} failed, {s} skipped (JUnit)")
elif read("campaign.log"):
    lines.append("2. Campaign on the simulator: no JUnit written, see the log")
else:
    lines.append("2. Campaign on the simulator: did not run")

if os.environ.get("NATIVE") != "true":
    lines.append("3. native_sim: skipped, no generated C next to the config "
                 "(the Action never generates C; EDS codegen is licensed)")
else:
    n = read("native.log")
    counts = [l.strip() for l in n.splitlines() if re.search(r"\d+ passed", l)]
    if not n:
        lines.append("3. native_sim: did not reach the conformance vectors (build or setup failed)")
    else:
        ok = "OK: conformance vectors passed" in n
        lines.append("3. native_sim conformance: " + ("; ".join(counts) or "no counts") + ("" if ok else " (FAIL)"))

lines.append(f"EDS scripts at {os.environ.get('EDS_REF', '?')[:12]}")

md = "### EDS conformance check\n\n" + "\n".join(f"- {l}" for l in lines) + "\n"
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
        fh.write(md)
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
        fh.write("text<<XA_EOF\n" + "\n".join(lines) + "\nXA_EOF\n")
print(md)
