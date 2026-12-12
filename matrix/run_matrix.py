#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the behaviour suite against each stack in a stacks file: one row per cell.

Each cell runs against a fresh server process in a fresh directory, so no
check inherits another's session, security state or NVM. Run it where the
CAN interface named by each stack exists (CI: vcan inside `unshare -rn`).

Security-relevant checks are not run unless --private is given, and their
cells read "not published". Never use --private where the output is public.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

NOT_PUBLISHED = "not published"


def list_checks(python):
    """[(check id, title, security relevant)] from the tester itself."""
    out = subprocess.run([python, "-m", "xaloqi.tester.conformance", "behaviour", "--list"],
                         check=True, capture_output=True, text=True).stdout
    checks = []
    for line in out.splitlines():
        m = re.match(r"(BEH-\S+)\s+(.*?)(?:\s+\[(.*)\])?$", line)
        if m:
            checks.append((m.group(1), m.group(2), "security-relevant" in (m.group(3) or "")))
    if not checks:
        sys.exit("no behaviour checks listed: is the pinned tester installed?")
    return checks


def run_cell(args, stack, check_id, profile, delay_s):
    """One check against one fresh server. Returns (outcome, detail)."""
    server = [part.format(build=args.build) for part in stack["server"]]
    with tempfile.TemporaryDirectory() as cwd:
        report = Path(cwd) / "report.json"
        proc = subprocess.Popen(server, cwd=cwd, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        try:
            time.sleep(delay_s)
            if proc.poll() is not None:
                return "not run", f"the server exited at start with code {proc.returncode}"
            cmd = [args.python, "-m", "xaloqi.tester.conformance", "behaviour",
                   "--profile", str(profile), "--interface", stack["interface"],
                   "--check", check_id, "--json", str(report)]
            if args.private:
                cmd.append("--private")
            try:
                subprocess.run(cmd, cwd=cwd, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=180)
            except subprocess.TimeoutExpired:
                return "not run", "the tester did not finish in 180 s"
        finally:
            proc.kill()
            proc.wait()
        if not report.exists():
            return "not run", "the tester wrote no report"
        item = json.loads(report.read_text())["results"][0]
        return item["outcome"], item.get("detail", "")


def command_for(stack, check_id, security):
    return ("python3 -m xaloqi.tester.conformance behaviour "
            f"--profile matrix/{stack['profile']} --interface {stack['interface']} "
            f"--check {check_id}" + (" --private" if security else ""))


def markdown(stacks, rows):
    head = ["Check"] + [s["name"] for s in stacks]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for row in rows:
        cells = [row["cells"][s["id"]]["outcome"] for s in stacks]
        lines.append(f"| {row['check']} {row['title']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stacks", default=str(here / "stacks.yaml"))
    parser.add_argument("--only", action="append", help="stack id (repeatable)")
    parser.add_argument("--build", required=True, help="directory holding the built samples")
    parser.add_argument("--out", required=True)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--private", action="store_true",
                        help="also run security-relevant checks; the output is then private")
    parser.add_argument("--fail-on", action="append", default=[],
                        help="stack id whose fail or not-run cells make the exit code 1")
    args = parser.parse_args()
    args.build = str(Path(args.build).resolve())

    stacks_file = Path(args.stacks).resolve()
    config = yaml.safe_load(stacks_file.read_text())
    stacks = [s for s in config["stacks"] if not args.only or s["id"] in args.only]
    delay_s = config.get("suite_start_delay_s", 1.5)

    rows = []
    for check_id, title, security in list_checks(args.python):
        row = {"check": check_id, "title": title, "cells": {}}
        for stack in stacks:
            if security and not args.private:
                outcome, detail = NOT_PUBLISHED, ""
            else:
                outcome, detail = run_cell(args, stack, check_id,
                                           stacks_file.parent / stack["profile"], delay_s)
            row["cells"][stack["id"]] = {
                "outcome": outcome, "detail": detail,
                "command": command_for(stack, check_id, security),
            }
            print(f"{check_id}  {stack['id']:<24} {outcome}", flush=True)
        rows.append(row)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "matrix.json").write_text(json.dumps(
        {"tester": config["tester"],
         "stacks": [{k: s[k] for k in ("id", "name", "repo", "tag", "commit", "sample", "profile") if k in s}
                    for s in stacks],
         "rows": rows}, indent=2) + "\n")
    (out / "matrix.md").write_text(markdown(stacks, rows))

    bad = [(r["check"], sid) for r in rows for sid in args.fail_on
           if sid in r["cells"] and r["cells"][sid]["outcome"] in ("fail", "not run")]
    for check_id, sid in bad:
        print(f"::error::{sid} {check_id}: fail or not run", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
