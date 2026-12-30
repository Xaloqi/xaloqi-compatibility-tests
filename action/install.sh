#!/usr/bin/env bash
# install.sh: the venv the EDS scripts use (<workspace>/.venv, workspace = the
# EDS checkout's parent) with pyyaml and the tester: PyPI by default, or a
# local wheel (TESTER_WHEEL).
set -euo pipefail
ws="$GITHUB_WORKSPACE/.xaloqi-eds"
python3 -m venv "$ws/.venv"
. "$ws/.venv/bin/activate"
pip install -q --upgrade pip
if [ -n "${TESTER_WHEEL:-}" ]; then
  pip install -q pyyaml "$(realpath -e "$TESTER_WHEEL")[can]"
else
  pip install -q pyyaml "xaloqi-tester[can]==${TESTER_VERSION:?}"
fi
testlab-run --help | grep -q -- --junit || {
  echo "FAIL: xaloqi-tester $(python3 -c 'import xaloqi; print(xaloqi.__version__)') has no --junit; use 1.9.0 or later"; exit 1; }
echo "xaloqi-tester $(python3 -c 'import xaloqi; print(xaloqi.__version__)')"
