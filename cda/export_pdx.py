#!/usr/bin/env python3
"""Export an EDS example's ODX description as a PDX.

Usage: export_pdx.py <EDS checkout> <example> <out.pdx>

Same path as EDS's own tests/test_odx_export.py: codegen.load_config ->
validate_config -> build_description -> odx_export.write_pdx. Only the public
EDS tools are used, so no licence is needed (`codegen --odx` on the command
line asks for one). write_pdx is byte-identical for one description and one
odxtools version. The printed digest covers the unpacked entries (name and
bytes), not the ZIP file, so a different zlib build cannot change it. It is
compared with the one recorded next to the committed MDD (see cda/README.md).
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path


def content_digest(pdx: Path) -> str:
    """sha256 over every entry, in name order: name, NUL, length, NUL, bytes."""
    h = hashlib.sha256()
    with zipfile.ZipFile(pdx) as z:
        for name in sorted(z.namelist()):
            data = z.read(name)
            h.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    eds, example, out = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
    sys.path.insert(0, str(eds / "tools"))
    import codegen  # noqa: E402  (EDS tools/codegen.py)
    import odx_export  # noqa: E402  (EDS tools/odx_export.py)

    cfg = codegen.load_config(eds / "examples" / example / "diagnostics_config.yaml")
    codegen.validate_config(cfg)
    desc = codegen.build_description(cfg)
    out.parent.mkdir(parents=True, exist_ok=True)
    odx_export.write_pdx(desc, str(out))
    print(content_digest(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
