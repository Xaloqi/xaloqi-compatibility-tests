#!/usr/bin/env bash
# native.sh: part 3, only for a directory with committed generated C. The EDS
# examples find EDS at ../.., so the directory is copied to
# EDS/examples/ci_app and built there with EDS build_native_sim.sh (no codegen:
# -DDIAG_SKIP_CODEGEN=ON), then EDS test_native_sim.sh runs the tester's ISO-TP
# and UDS SID conformance vectors against it on vcan zcan0.
set -euo pipefail
eds="$GITHUB_WORKSPACE/.xaloqi-eds/EDS"
skill="$eds/extras/agent-skill/scripts"
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends gcc-multilib g++-multilib device-tree-compiler ninja-build >/dev/null
sudo modprobe vcan 2>/dev/null || {
  sudo apt-get install -y -qq "linux-modules-extra-$(uname -r)" >/dev/null && sudo modprobe vcan; }
ip link show zcan0 >/dev/null 2>&1 || { sudo ip link add dev zcan0 type vcan && sudo ip link set up zcan0; }
rm -rf "$eds/examples/ci_app"
cp -r "$XA_APP" "$eds/examples/ci_app"
if [ -n "${TESTER_WHEEL:-}" ]; then export XALOQI_TESTER_WHEEL="$(realpath -e "$TESTER_WHEEL")"; fi
export XALOQI_TESTER_VERSION="${TESTER_VERSION:?}"
bash "$skill/setup.sh" "$eds" 2>&1 | tee "$XA_OUT/setup.log" | command tail -n 3
bash "$skill/build_native_sim.sh" "$eds" ci_app > "$XA_OUT/build.log" 2>&1 || {
  command tail -n 40 "$XA_OUT/build.log"; echo "FAIL: native_sim build (log: $XA_OUT/build.log)"; exit 1; }
command tail -n 1 "$XA_OUT/build.log"
bash "$skill/test_native_sim.sh" "$eds" "$GITHUB_WORKSPACE/.xaloqi-eds/build/ci_app/zephyr/zephyr.exe" "$XA_CONFIG" \
  2>&1 | tee "$XA_OUT/native.log"
