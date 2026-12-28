#!/usr/bin/env bash
# LOCAL ONLY. Rebuild fixtures/<example>.mdd and its .source record.
#
# odx-converter is built from the ISO 22901-1 ODX schema (odx_2_2_0.xsd), which
# cannot be redistributed: neither the schema nor a converter built from it
# goes to GitHub (not as a secret, a cache, an artifact or an image). So the
# conversion runs here, on a machine with a licensed copy, and only the
# resulting MDD (our own description, no schema content) is committed.
#
# Usage: regenerate_mdd.sh <EDS checkout at EDS_COMMIT> <odx-converter clone>
#   The clone must be at ODX_CONVERTER_COMMIT with the schema in
#   converter/src/main/resources/schema/, and built (./gradlew shadowJar), so
#   that converter/build/libs/converter-all.jar exists. Java runs in docker
#   (eclipse-temurin:21-jdk); Python needs odxtools==ODXTOOLS_VERSION.
# Env: PYTHON (default python3), EXAMPLE (default basic_ecu_cda_demo).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=pins.env
. "$HERE/pins.env"
EDS="$(cd "$1" && pwd)"; CONV="$(cd "$2" && pwd)"
PY="${PYTHON:-python3}"; EXAMPLE="${EXAMPLE:-basic_ecu_cda_demo}"

fail() { echo "regenerate_mdd.sh: $*" >&2; exit 1; }
[ "$(git -C "$EDS" rev-parse HEAD 2>/dev/null || true)" = "$EDS_COMMIT" ] \
  || fail "$EDS is not a git checkout at EDS_COMMIT $EDS_COMMIT"
[ "$(git -C "$CONV" rev-parse HEAD)" = "$ODX_CONVERTER_COMMIT" ] \
  || fail "$CONV is not at ODX_CONVERTER_COMMIT $ODX_CONVERTER_COMMIT"
JAR="$CONV/converter/build/libs/converter-all.jar"
[ -f "$JAR" ] || fail "no $JAR: build it first (./gradlew shadowJar, needs the schema)"
have="$("$PY" -c 'import odxtools; print(odxtools.__version__)')"
[ "$have" = "$ODXTOOLS_VERSION" ] || fail "odxtools $have, need $ODXTOOLS_VERSION"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/pdx" "$TMP/mdd"
DIGEST="$("$PY" "$HERE/export_pdx.py" "$EDS" "$EXAMPLE" "$TMP/pdx/$EXAMPLE.pdx")"
docker run --rm -u "$(id -u):$(id -g)" \
  -v "$(dirname "$JAR")":/conv:ro -v "$TMP/pdx":/in:ro -v "$TMP/mdd":/out \
  eclipse-temurin:21-jdk java -jar /conv/converter-all.jar convert -O /out "/in/$EXAMPLE.pdx"
[ -s "$TMP/mdd/$EXAMPLE.mdd" ] || fail "the converter wrote no MDD"
cp "$TMP/mdd/$EXAMPLE.mdd" "$HERE/fixtures/$EXAMPLE.mdd"
cat > "$HERE/fixtures/$EXAMPLE.source" <<SRC
# What fixtures/$EXAMPLE.mdd was made from. Written by regenerate_mdd.sh;
# CI recomputes pdx_content_sha256 and fails if it differs (cda/README.md).
example=$EXAMPLE
eds_commit=$EDS_COMMIT
odxtools=$ODXTOOLS_VERSION
odx_converter_commit=$ODX_CONVERTER_COMMIT
pdx_content_sha256=$DIGEST
SRC
echo "wrote fixtures/$EXAMPLE.mdd (PDX content $DIGEST)"
