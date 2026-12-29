# The real OpenSOVD CDA against a real EDS ECU

The workflow [`cda.yml`](../.github/workflows/cda.yml) runs the Eclipse
OpenSOVD [Classic Diagnostic Adapter](https://github.com/eclipse-opensovd/classic-diagnostic-adapter)
(CDA) against EDS's `examples/basic_ecu_cda_demo`. The ECU runs on Zephyr
`native_sim`, the CDA reads it over a `vxcan` pair, and the CDA's database is
the MDD made from that example's own ODX description. The CDA uses no CAN ID
mapping: it gets the IDs from our MDD. The only extra setting is the per-ECU
`protocol = "UDS_CAN"` line in [`cda.toml`](cda.toml).

## What the job checks

1. **Online:** `GET /sovd/v1/components/basicecu_cda_demo/status` →
   `"status": "ready"`, `"x-sovd2uds-state": "Online"`. That needs discovery
   on our physical request ID and variant detection with `22 FF 00`.
2. **Four DID reads, decoded with our encodings.** For each one, the `data`
   object of `GET .../data/<id>` must equal ours exactly: the value under our
   key, plus `DID_PR` (the echoed DID).

   | DID | SOVD id | Raw from the ECU | Expected | What it shows |
   |---|---|---|---|---|
   | 0xF190 | `Vehicle_Identification_Number` | 17 × `00` | 17 × U+0000 | ASCII, 20-byte multi-frame response |
   | 0x0500 | `Coolant_Temperature` | `00` | `-40` | our offset (−40) |
   | 0x0C00 | `Engine_Speed` | `00 00` | `0.0` | our scale (0.25), uint16 |
   | 0xF186 | `ActiveDiagnosticSession` | `01` | `"default"` | the stack's session DID as an enum name |

3. **`GET .../faults`** lists exactly our two DTCs (`C00100`, `C00200`), each
   with our text and the status the ECU sends: mask `50`, every status bit
   compared.
4. **Fail-first:** the comparison runs again with each expected value changed
   in turn. Each change must fail the check.

The expected values come from the pinned EDS, never from a CDA answer.
[`expected_values.py`](expected_values.py) reads the example's
`diagnostics_config.yaml` through EDS's own `codegen.build_description`. That
is the same description the PDX, and so the MDD, is exported from. It gives
the names, encodings, session enum and DTC texts. The raw bytes come from the
example's `generated/did_handlers.c` stubs (all zeros at v1.38.0), the start
session is `default` (0x01), and the DTC status is `DTC_STATUS_INIT_AND_CLEARED`
from `config/dtc_database.h`.

Not checked: session changes and routines (they needed an exporter change that
was reverted), DTC severity and scope, snapshot and extended data, `DELETE /faults`,
security access. The stub values are zeros, so the engine speed read shows the
type and length, not the scale. The coolant read is the one that proves an
encoding is applied.

## Files

| File | What it is |
|---|---|
| `pins.env` | Every pinned version: the CDA, odx-converter, EDS, odxtools, Rust |
| `Dockerfile` | The CDA built from source with `--features can`, plus the tools `run_cda.sh` needs |
| `cda.toml` | CDA config: the CDA's own CAN example without its FLXC1000 entries, plus the `protocol` line |
| `run_cda.sh` | Runs inside the image: vxcan, the ECU, the CDA, then waits for online |
| `fetch_sovd.sh` | Runs inside the image: `run_cda.sh`, then saves the CDA's answers for the expected DIDs and `GET /faults` |
| `expected_values.py` | Pinned EDS → `expected.json`, the values the CDA must answer |
| `check_values.py` | Compares the saved answers with `expected.json`; `--self-test` is the fail-first check |
| `export_pdx.py` | EDS example → PDX, using only EDS's public tools, and prints its content digest |
| `fixtures/basic_ecu_cda_demo.mdd` | The MDD the CDA loads |
| `fixtures/basic_ecu_cda_demo.source` | What that MDD was made from, including the PDX content digest |
| `regenerate_mdd.sh` | Local only: rebuilds the MDD and its `.source` |

## Why the MDD is committed

odx-converter (PDX → MDD) is built from the ODX XML schema in ISO 22901-1
Annex C. That schema can't be redistributed, and the CDA project doesn't ship
a converter binary for the same reason. So neither the schema nor a converter
built from it is put on GitHub: not as a secret, a cache, an artifact or an
image. The conversion runs locally on a machine with a licensed copy, and
only the MDD is committed. The MDD holds our own description and no schema
content.

To keep the fixture honest, CI exports the PDX again from the pinned EDS and
compares a digest of its contents with the one in the `.source` file. The
digest covers the unpacked entries, because `write_pdx` gives the same bytes
for the same description and odxtools version, but the ZIP compression could
differ between zlib builds. The MDD itself isn't byte-stable (two conversions
of the same PDX differ), so it isn't hashed. If the digests differ, the job
fails and says to regenerate.

## Changing a pin

- **CDA or Rust**: edit `pins.env`. The image tag changes, so the next run
  builds the image (about 5 min) and pushes it to `ghcr.io/xaloqi/compat-cda`.
  After that, runs pull it.
- **EDS, odxtools or odx-converter**: edit `pins.env`, then regenerate the
  fixture and commit both:

  ```sh
  # EDS checkout at EDS_COMMIT; odx-converter clone at ODX_CONVERTER_COMMIT with
  # the schema in converter/src/main/resources/schema/ and ./gradlew shadowJar done
  PYTHON=/path/to/python-with-odxtools cda/regenerate_mdd.sh <EDS> <odx-converter>
  ```

## Run it locally

Needs Docker, the `vxcan` kernel module (`sudo modprobe vxcan`) and a
`basic_ecu_cda_demo` build for `native_sim` with
`-DDIAG_SKIP_CODEGEN=ON` and EDS's `boards/native_sim/native_sim_realcan.{conf,overlay}`
(see the workflow's build step).

```sh
. cda/pins.env
docker build --build-arg CDA_COMMIT=$CDA_COMMIT --build-arg RUST_VERSION=$CDA_RUST_VERSION -t compat-cda cda/
mkdir -p out/run
python cda/expected_values.py <EDS at EDS_COMMIT> basic_ecu_cda_demo > out/run/expected.json  # needs pyyaml, jinja2
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW \
  -v $PWD/cda:/cda:ro -v <build>/zephyr/zephyr.exe:/in/zephyr.exe:ro -v $PWD/out/run:/out \
  compat-cda /cda/fetch_sovd.sh /in/zephyr.exe /cda/fixtures/basic_ecu_cda_demo.mdd /cda/cda.toml /out/expected.json /out
python cda/check_values.py out/run/expected.json out/run/sovd
python cda/check_values.py --self-test out/run/expected.json out/run/sovd
```

Logs (ECU, CDA, `candump`, the status JSON) and the CDA's answers (`sovd/`)
end up in `out/run/`.
