#!/usr/bin/env bash
# Start the ECU and the CDA (run_cda.sh, CDA_KEEP_RUNNING=1), then save the
# CDA's answers for everything in expected.json: one GET per data path, and
# GET /faults. Runs INSIDE the image, as run_cda.sh does. It only fetches;
# check_values.py compares on the runner, against values from the pinned EDS.
#
# Usage: fetch_sovd.sh <zephyr.exe> <ecu.mdd> <cda.toml> <expected.json> <out dir>
# Out:   <out dir>/sovd/<name>.json (body) and <name>.http (status code)
# Exit:  run_cda.sh's code if not online; 1 if a request got no HTTP answer.
set -euo pipefail

EXE="$1"; MDD="$2"; CFG="$3"; EXPECTED="$4"; OUT="$5"
ECU="${CDA_ECU:-BasicECU_CDA_Demo}"
COMPONENT="$(echo "$ECU" | tr '[:upper:]' '[:lower:]')"
ROOT="http://127.0.0.1:20002/sovd/v1"
BASE="$ROOT/components/$COMPONENT"

CDA_KEEP_RUNNING=1 /cda/run_cda.sh "$EXE" "$MDD" "$CFG" "$OUT"

mkdir -p "$OUT/sovd"
# The CDA wants a bearer token on every component request; it issues one for
# any client (no auth backend configured in cda.toml). No lock: reads don't need one.
token="$(curl -sf -X POST "$ROOT/authorize" -H 'content-type: application/json' \
  -d '{"client_id":"compat-tests","client_secret":"none"}' | jq -r .access_token)"
[ -n "$token" ] && [ "$token" != null ] || { echo "fetch_sovd.sh: no token from /authorize" >&2; exit 1; }

err=0
get() {  # get <path> <name>
  local code
  code="$(curl -s -o "$OUT/sovd/$2.json" -w '%{http_code}' -H "Authorization: Bearer $token" "$BASE/$1")" || code=000
  echo "$code" > "$OUT/sovd/$2.http"
  echo "GET $1 -> HTTP $code"
  [ "$code" != 000 ] || err=1
}

for path in $(jq -r '.data[].path' "$EXPECTED"); do
  get "$path" "${path//\//_}"
done
get faults faults

pkill opensovd-cda 2>/dev/null || true
pkill -f zephyr.exe 2>/dev/null || true
pkill candump 2>/dev/null || true
exit "$err"
