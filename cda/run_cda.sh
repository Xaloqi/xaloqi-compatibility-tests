#!/usr/bin/env bash
# Start an EDS native_sim ECU and the OpenSOVD CDA on one vxcan pair and wait
# until the CDA reports the ECU online. Runs INSIDE the image built from
# cda/Dockerfile, started with --cap-add=NET_ADMIN --cap-add=NET_RAW (vxcan
# lives in the container's network namespace; the host only needs the vxcan
# module loaded).
#
# Usage: run_cda.sh <zephyr.exe> <ecu.mdd> <cda.toml> <out dir>
# Env:   CDA_ECU (MDD/ECU name, default BasicECU_CDA_Demo)
#        CDA_ONLINE_TIMEOUT_S (default 60)
#        CDA_KEEP_RUNNING=1 leaves both processes up after "online" (part 2)
# Exit:  0 online; 1 not online in time; 2 setup error. Logs go to <out dir>.
set -euo pipefail

EXE="$1"; MDD="$2"; CFG="$3"; OUT="$4"
ECU="${CDA_ECU:-BasicECU_CDA_Demo}"
COMPONENT="$(echo "$ECU" | tr '[:upper:]' '[:lower:]')"
TIMEOUT="${CDA_ONLINE_TIMEOUT_S:-60}"
BASE="http://127.0.0.1:20002/sovd/v1"
mkdir -p "$OUT"

for f in "$EXE" "$MDD" "$CFG"; do
  [ -f "$f" ] || { echo "run_cda.sh: missing $f" >&2; exit 2; }
done

dump_logs() {
  for f in eds cda candump; do
    echo "--- $f.log (last 60 lines) ---"
    tail -n 60 "$OUT/$f.log" 2>/dev/null || true
  done
}

# vxcan0 is the CDA's side; vxcan1 is the ECU's, with the altname zcan0 that
# EDS's native_sim_realcan.overlay (native-linux-can) opens by default.
ip link add dev vxcan0 type vxcan peer name vxcan1 || {
  echo "run_cda.sh: cannot create vxcan (host module loaded? NET_ADMIN?)" >&2; exit 2; }
ip link set vxcan0 up
ip link set vxcan1 up
ip link property add dev vxcan1 altname zcan0

RUN=/cda-run
mkdir -p "$RUN/mdds" "$RUN/flash"
cp "$MDD" "$RUN/mdds/$ECU.mdd"
cp "$CFG" "$RUN/cda.toml"
cp "$CFG" "$OUT/cda.toml"

candump -ta vxcan1 > "$OUT/candump.log" 2>&1 &
cp "$EXE" "$RUN/zephyr.exe"; chmod +x "$RUN/zephyr.exe"
"$RUN/zephyr.exe" > "$OUT/eds.log" 2>&1 &
EDS_PID=$!
sleep 1
kill -0 "$EDS_PID" 2>/dev/null || { echo "run_cda.sh: the ECU exited at start" >&2; dump_logs; exit 2; }

( cd "$RUN" && CDA_CONFIG_FILE="$RUN/cda.toml" RUST_LOG="${RUST_LOG:-info}" \
    exec opensovd-cda > "$OUT/cda.log" 2>&1 ) &
CDA_PID=$!

# Online = GET {component}/status says "x-sovd2uds-state": "Online" (the
# CDA's ECU state after discovery and variant detection) and "status": "ready".
state=""
for i in $(seq 1 "$TIMEOUT"); do
  sleep 1
  kill -0 "$CDA_PID" 2>/dev/null || { echo "run_cda.sh: the CDA exited" >&2; dump_logs; exit 1; }
  if body="$(curl -sf "$BASE/components/$COMPONENT/status")"; then
    echo "$body" > "$OUT/status.json"
    state="$(jq -r '"\(.status)/\(.["x-sovd2uds-state"])"' <<<"$body")"
    if [ "$state" = "ready/Online" ]; then
      echo "CDA reports $COMPONENT online after ${i}s"
      jq . <<<"$body"
      curl -sf "$BASE/components/$COMPONENT" | jq . > "$OUT/component.json" || true
      break
    fi
  fi
done

if [ "$state" != "ready/Online" ]; then
  echo "run_cda.sh: $COMPONENT not online after ${TIMEOUT}s (last status/state: '${state:-no answer}')" >&2
  curl -s "$BASE/components" > "$OUT/components.json" 2>/dev/null || true
  dump_logs
  exit 1
fi

if [ "${CDA_KEEP_RUNNING:-0}" = 1 ]; then
  echo "both processes left running (CDA_KEEP_RUNNING=1)"
  exit 0
fi
kill "$CDA_PID" "$EDS_PID" 2>/dev/null || true
sleep 1
pkill candump 2>/dev/null || true
exit 0
