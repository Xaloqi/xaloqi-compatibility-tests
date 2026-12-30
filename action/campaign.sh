#!/usr/bin/env bash
# campaign.sh: EDS run_campaign.sh on the config (and CAMPAIGN, if given), then
# the JUnit file to JUNIT. The JUnit is kept when the campaign fails.
set -uo pipefail
eds="$GITHUB_WORKSPACE/.xaloqi-eds/EDS"
camp=""
if [ -n "${CAMPAIGN:-}" ]; then camp="$(realpath -e "$CAMPAIGN")" || { echo "FAIL: campaign not found: $CAMPAIGN"; exit 1; }; fi
rc=0
bash "$eds/extras/agent-skill/scripts/run_campaign.sh" "$eds" "$XA_CONFIG" "$camp" "$XA_OUT/campaign" \
  2>&1 | tee "$XA_OUT/campaign.log" || rc=$?
if [ -f "$XA_OUT/campaign/junit.xml" ]; then
  mkdir -p "$(dirname "$JUNIT")"
  cp "$XA_OUT/campaign/junit.xml" "$JUNIT"
  echo "junit=$JUNIT" >> "$GITHUB_OUTPUT"
  echo "JUnit: $JUNIT"
fi
exit "$rc"
