#!/usr/bin/env bash
# detect.sh: resolve the config, decide whether part 3 runs (generated C next to it).
set -euo pipefail
cfg="$(realpath -e "${CONFIG:?config}")" || { echo "FAIL: config not found: $CONFIG"; exit 1; }
app="$(dirname "$cfg")"
out="${RUNNER_TEMP:?}/xaloqi-action"
mkdir -p "$out"
{ echo "XA_CONFIG=$cfg"; echo "XA_APP=$app"; echo "XA_OUT=$out"; } >> "$GITHUB_ENV"
if compgen -G "$app/generated/*.c" >/dev/null; then
  echo "native=true" >> "$GITHUB_OUTPUT"
  echo "Generated C found in $app/generated: part 3 (native_sim) will run."
else
  echo "native=false" >> "$GITHUB_OUTPUT"
  echo "No generated C in $app/generated: part 3 (native_sim) is skipped."
  echo "Generating C from a YAML needs the licensed EDS codegen; this Action never generates C."
fi
