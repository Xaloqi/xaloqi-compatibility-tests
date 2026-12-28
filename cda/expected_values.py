#!/usr/bin/env python3
"""Work out what the CDA must answer, from the pinned EDS alone.

Usage: expected_values.py <EDS checkout> <example> > expected.json

Nothing here comes from a CDA answer. Each value is built from the EDS
checkout the ECU was built from:

- names, encodings, the session enum and the DTC texts: the example's
  diagnostics_config.yaml, read with EDS's own codegen.load_config ->
  validate_config -> build_description (the same description the ODX, and so
  the committed MDD, is exported from);
- the raw bytes the ECU sends for an application DID: the stub backing store
  in the example's generated/did_handlers.c (the build uses
  -DDIAG_SKIP_CODEGEN=ON, so that file is what runs);
- the ECU's start session: default (0x01), the ISO 14229-1 power-up session;
- the DTC status the ECU reports before any test runs:
  DTC_STATUS_INIT_AND_CLEARED in EDS config/dtc_database.h.

The SOVD data id is the ODX SHORT-NAME EDS gives the DID
(odx_export.short_name), which is also the key of the decoded value; DID_PR
is the response parameter odx_export names for the echoed DID.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# The four reads compat#29 asks for: a multi-frame ASCII DID, an offset, a
# scale, and the stack's session DID as an enum name.
DIDS = ["0xF190", "0x0500", "0x0C00", "0xF186"]

# ISO 14229-1 DTC status bits, bit 0 first, as the CDA names them.
STATUS_BITS = [
    "testFailed", "testFailedThisOperationCycle", "pendingDTC", "confirmedDTC",
    "testNotCompletedSinceLastClear", "testFailedSinceLastClear",
    "testNotCompletedThisOperationCycle", "warningIndicatorRequested",
]
DEFAULT_SESSION_ID = 0x01


def stub_bytes(handlers_c: str, did: str, length: int) -> bytes:
    """The initialiser of the stub array that follows 'Stub backing store for DID <id>'."""
    m = re.search(
        r"Stub backing store for DID " + re.escape(did.upper().replace("0X", "0x"))
        + r"\b.*?static\s+uint8_t\s+\w+\[(\d+)U?\]\s*=\s*\{([^}]*)\}",
        handlers_c, re.S)
    if not m:
        sys.exit(f"expected_values.py: no stub backing store for DID {did} in generated/did_handlers.c")
    if int(m.group(1)) != length:
        sys.exit(f"expected_values.py: DID {did} stub is {m.group(1)} bytes, the YAML says {length}")
    items = [int(x.strip().rstrip("uU"), 0) for x in m.group(2).split(",") if x.strip()]
    return bytes(items + [0] * (length - len(items)))  # C zero-fills the rest


def decode(raw: bytes, enc: dict):
    """Physical value for the EDS encodings these DIDs use."""
    t = enc["type"]
    if t == "ascii":
        return raw.decode("ascii")
    if t in ("uint8", "uint16", "uint32"):
        n = int.from_bytes(raw, "big" if enc.get("byte_order", "big") == "big" else "little")
        return n * enc.get("scale", 1) + enc.get("offset", 0)
    if t == "enum":
        n = int.from_bytes(raw, "big")
        names = [v["name"] for v in enc["values"] if v["value"] == n]
        if len(names) != 1:
            sys.exit(f"expected_values.py: enum value {n} not in {enc['values']}")
        return names[0]
    sys.exit(f"expected_values.py: encoding {t} not handled")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    eds, example = Path(sys.argv[1]).resolve(), sys.argv[2]
    ex = eds / "examples" / example
    sys.path.insert(0, str(eds / "tools"))
    import codegen  # noqa: E402  (EDS tools/codegen.py)
    import odx_export  # noqa: E402  (EDS tools/odx_export.py)

    cfg = codegen.load_config(ex / "diagnostics_config.yaml")
    codegen.validate_config(cfg)
    desc = codegen.build_description(cfg)
    handlers_c = (ex / "generated" / "did_handlers.c").read_text()
    dids = {d["id"].upper(): d for d in desc["dids"]}

    data = []
    for did_id in DIDS:
        did = dids[did_id.upper()]
        enc = did["encoding"]
        if did.get("served_by") == "stack":
            if did_id.upper() != "0XF186":
                sys.exit(f"expected_values.py: no rule for the stack DID {did_id}")
            raw = DEFAULT_SESSION_ID.to_bytes(did["length"], "big")
            source = "stack DID, ECU in its start session (default, 0x01)"
        else:
            raw = stub_bytes(handlers_c, did_id, did["length"])
            source = "generated/did_handlers.c stub"
        key = odx_export.short_name(did["name"])
        data.append({
            "did": did_id, "name": did["name"], "path": f"data/{key}", "key": key,
            "raw": raw.hex(), "encoding": enc, "source": source,
            # The whole decoded response: our value, and the echoed DID under
            # the name odx_export gives the 0x62 response's matching parameter.
            "decoded": {key: decode(raw, enc), "DID_PR": int(did_id, 16)},
        })

    hdr = (eds / "config" / "dtc_database.h").read_text()
    m = re.search(r"#define\s+DTC_STATUS_INIT_AND_CLEARED\s+\(?\s*(0x[0-9A-Fa-f]+)U?\s*\)?", hdr)
    if not m:
        sys.exit("expected_values.py: DTC_STATUS_INIT_AND_CLEARED not found in config/dtc_database.h")
    status = int(m.group(1), 16)
    bits = {name: bool(status >> i & 1) for i, name in enumerate(STATUS_BITS)}
    faults = [{"code": f"{int(d['code'], 16):06X}", "fault_name": d["description"],
               "status": {**bits, "mask": f"{status:02X}"}} for d in desc["dtcs"]]

    json.dump({"example": example, "data": data, "faults": faults}, sys.stdout, indent=2, ensure_ascii=True)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
