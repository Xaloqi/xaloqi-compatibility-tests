# The real OpenSOVD CDA against a real EDS ECU

The workflow [`cda.yml`](../.github/workflows/cda.yml) runs the Eclipse
OpenSOVD [Classic Diagnostic Adapter](https://github.com/eclipse-opensovd/classic-diagnostic-adapter)
(CDA) against EDS's `examples/basic_ecu_cda_demo`. The ECU runs on Zephyr
`native_sim`, the CDA reads it over a `vxcan` pair, and the CDA's database is
the MDD made from that example's own ODX description. The CDA uses no CAN ID
mapping: it gets the IDs from our MDD. The only extra setting is the per-ECU
`protocol = "UDS_CAN"` line in [`cda.toml`](cda.toml).

What the job checks today: the CDA reports the ECU online
(`GET /sovd/v1/components/basicecu_cda_demo/status` →
`"status": "ready"`, `"x-sovd2uds-state": "Online"`), which needs discovery
on our physical request ID and variant detection with `22 FF 00`. Assertions
on DID values and faults come next (compat#29, part 2). Session changes and
routines are out of scope.

## Files

| File | What it is |
|---|---|
| `pins.env` | Every pinned version: the CDA, odx-converter, EDS, odxtools, Rust |
| `Dockerfile` | The CDA built from source with `--features can`, plus the tools `run_cda.sh` needs |
| `cda.toml` | CDA config: the CDA's own CAN example without its FLXC1000 entries, plus the `protocol` line |
| `run_cda.sh` | Runs inside the image: vxcan, the ECU, the CDA, then waits for online |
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
docker run --rm --cap-add=NET_ADMIN --cap-add=NET_RAW \
  -v $PWD/cda:/cda:ro -v <build>/zephyr/zephyr.exe:/in/zephyr.exe:ro -v $PWD/out/run:/out \
  compat-cda /cda/run_cda.sh /in/zephyr.exe /cda/fixtures/basic_ecu_cda_demo.mdd /cda/cda.toml /out
```

Logs (ECU, CDA, `candump`, the status JSON) end up in `out/run/`.
