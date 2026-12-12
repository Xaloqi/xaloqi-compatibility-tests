# Behaviour matrix

The behaviour suite of `xaloqi-tester` (`python3 -m xaloqi.tester.conformance behaviour`) run against pinned
samples. Each cell is one check against a fresh server process.

A cell is the observed behaviour of the named sample at the named commit, with the profile in `profiles/`. It is
not a statement about what a stack can or cannot do, not a score, and not a conformance claim.

Results: `pass`, `fail`, `not configured` (the sample does not offer what the check needs), `not applicable`,
`not run`, and `not published` (security-relevant checks, which this repository does not run).

```bash
# a vcan named as stacks.yaml says (zcan0 for native_sim), then:
python3 matrix/run_matrix.py --only eds --build <directory with eds/zephyr/zephyr.exe> --out reports
```
