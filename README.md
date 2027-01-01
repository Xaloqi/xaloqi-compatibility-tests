# Xaloqi Compatibility Tests

[![Compatibility](https://github.com/Xaloqi/xaloqi-compatibility-tests/actions/workflows/compat.yml/badge.svg)](https://github.com/Xaloqi/xaloqi-compatibility-tests/actions/workflows/compat.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

One campaign. Four ECU variants. Three real-transport paths validated. One documented infrastructure gap.

This repository runs an identical [Xaloqi TestLab](https://github.com/Xaloqi/xaloqi-testlab-core)
campaign against all four Xaloqi ECU simulator variants (CAN/DoIP × Zephyr/FreeRTOS). 
Three variants are currently validated end to end against real transports. 
The remaining FreeRTOS/CAN variant is explicitly tracked as experimental because the current QEMU target provides no usable CAN path to host SocketCAN. 
See COVERAGE.md and issue #3 for the evidence and limitation.

**All three validated paths run with no hardware at all** — including one that
runs a real cross-compiled ARM firmware image under emulation, serving DoIP over
an emulated Ethernet MAC. If you are validating ECU workloads in a virtual guest,
or building on a software-defined-vehicle platform whose layers stop below
diagnostics, start at [Why this matters](#why-this-matters).

**The quick check below (`--virtual`) runs entirely on the free, public
[`xaloqi-tester`](https://pypi.org/project/xaloqi-tester/) package — no
license, no private-repo access.** The full four-target build matrix uses
real transports (`socketcan` for the CAN targets, `doip` for the DoIP
ones) — both are TestLab Pro features and require a license — see
[Core vs. Pro](#core-vs-pro-what-this-repo-needs) below.

---

## Compatibility matrix

> **Three of the four variants are validated end to end against real transports;
> one is not.** [`COVERAGE.md`](COVERAGE.md) is the precise statement of what
> this repository does and does not prove, with the evidence and the reason
> for the remaining gap. Read that before relying on this as validation evidence.

| Target | Transport | RTOS | Build |
|---|---|---|---|
| `basic_ecu` | CAN (ISO-TP, vcan0) | Zephyr 3.7 native_sim | `west build` |
| `basic_ecu_doip` | DoIP (ISO 13400, TCP) | Zephyr 3.7 native_sim | `west build` |
| `basic_ecu_freertos` | CAN (ISO-TP, vcan0) | FreeRTOS / QEMU Cortex-M4 | CMake + Ninja |
| `basic_ecu_doip_freertos` | DoIP (ISO 13400, TCP) | FreeRTOS + lwIP / QEMU `mps2-an386`, emulated LAN9118 MAC | CMake + Ninja |

---

## What is tested

Every run exercises the same six UDS services against each ECU variant:

| Service | UDS code | Campaign step |
|---|---|---|
| TesterPresent | 0x3E | `tester_present` |
| DiagnosticSessionControl | 0x10 | `session: extended` |
| SecurityAccess (AES-128-CMAC) | 0x27 | `security_access: level 1` |
| ReadDataByIdentifier — VIN | 0x22 | `read_did: 0xF190` |
| ReadDTCInformation | 0x19 | `read_dtc` |
| ClearDiagnosticInformation | 0x14 | `clear_dtc: 0xFFFFFF` |

The campaign YAML ([`campaigns/core_validation.yaml`](campaigns/core_validation.yaml))
is **byte-for-byte identical** for all four targets. Only the transport config
changes per target.

---

## Run it yourself

### Option A — Quick check (in-process, no builds, no hardware)

Requires only Python 3.11 or newer and the free, public `xaloqi-tester` package —
no license, no private-repo access:

```bash
git clone https://github.com/Xaloqi/xaloqi-compatibility-tests
cd xaloqi-compatibility-tests

pip install xaloqi-tester

# Run the virtual validation — proves the campaign YAML is correct
./run_compat.sh --virtual
```

Expected output:

```
═══════════════════════════════════════════════════════════════
  Xaloqi Compatibility Tests
═══════════════════════════════════════════════════════════════

── Step 1: Virtual validation (in-process VirtualBus + ECU sim) ──

  Running campaign against virtual...
  ✔ virtual → PASS  (reports/virtual_run.json)

  RESULT: virtual validation PASSED  (campaign YAML is correct)
```

### Option B — Full matrix (all four ECU builds)

Requires Zephyr SDK, FreeRTOS-Kernel, QEMU, and the Xaloqi EDS repo as a sibling
directory (`../EDS`). **All four targets connect over a real transport**
(`socketcan` for the CAN targets, `doip` for the DoIP ones) and need
TestLab Pro — see [Core vs. Pro](#core-vs-pro-what-this-repo-needs).

```bash
# Set up vcan0 (once per boot)
sudo modprobe vcan
sudo ip link add dev vcan0 type vcan
sudo ip link set up vcan0

# Run everything (needs a TestLab licence key: ~/.xaloqi/testlab.key or XALOQI_TESTLAB_KEY)
EDS_ROOT=../EDS FREERTOS_DIR=/opt/freertos-kernel ./run_compat.sh
```

Results land in `reports/`:

```
reports/
  virtual_run.json
  basic_ecu_run.json
  basic_ecu_doip_run.json
  basic_ecu_freertos_run.json
  basic_ecu_doip_freertos_run.json
```

Generate an HTML report comparing all four:

```bash
testlab report \
  --results reports/basic_ecu_run.json \
            reports/basic_ecu_doip_run.json \
            reports/basic_ecu_freertos_run.json \
            reports/basic_ecu_doip_freertos_run.json \
  --out reports/compat_matrix.html
```

---

## EDS conformance in your CI (GitHub Action)

[`action.yml`](action.yml) checks an EDS `diagnostics_config.yaml` in your own
repository's CI. It uses only free tools: the scripts of EDS
[`extras/agent-skill`](https://github.com/Xaloqi/EDS/tree/main/extras/agent-skill)
at a pinned EDS commit, and the free tester
[`xaloqi-tester`](https://pypi.org/project/xaloqi-tester/) from PyPI.

```yaml
jobs:
  eds:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      checks: write          # only for the test reporter below
    steps:
      - uses: actions/checkout@v4
      - id: eds
        uses: Xaloqi/xaloqi-compatibility-tests@main   # pin a commit SHA
        with:
          config: ecu/diagnostics_config.yaml
          # campaign: ecu/my_campaign.yaml   # optional
          # junit: xaloqi-junit.xml          # default
      - if: always()
        uses: dorny/test-reporter@14de1c42f731ff496d1e7aab59552145f4d84f13  # v3.3.3
        with:
          name: EDS campaign
          path: ${{ steps.eds.outputs.junit }}
          reporter: java-junit
```

What it runs:

| Part | When | What |
|---|---|---|
| 1. Validate | always | The structure of the YAML: the `can:` and `dids:` sections, 11-bit CAN IDs, unique DIDs. A problem fails the job with its path. |
| 2. Campaign | always | Your campaign, or one that reads every readable DID, against the tester's simulator built from the YAML (`--virtual --sim-from-config`). Written as JUnit (`--junit`, tester 1.9.0 or later). |
| 3. native_sim | only if the YAML's directory has `generated/*.c` | That directory built for native_sim against EDS at `eds-ref`, then the tester's ISO-TP and UDS SID conformance vectors over virtual CAN. |

**The Action never generates C.** Generating C from a YAML needs the licensed
EDS codegen (see EDS [`COMMERCIAL_NOTICE.md`](https://github.com/Xaloqi/EDS/blob/main/COMMERCIAL_NOTICE.md)).
Without generated C, part 3 is skipped and the summary says so: the job does
not fail. With it, your generated C must come from the same EDS version as
`eds-ref`. Part 1 checks the structure only, not codegen's own validation
rules. Part 2 tests the YAML against a simulator, not your ECU.

Inputs: `config` (required), `campaign`, `tester-version` (default `1.10.0`),
`junit`, `eds-ref`. Outputs: `junit`, `native` (`ran` or `skipped`), `summary`.
The job summary has one line per part.

This repository tests the Action from a fresh directory in
[`action-test.yml`](.github/workflows/action-test.yml): a YAML alone, a broken
YAML (the job must fail with the validator's message), and the bundled
`basic_ecu` example with its committed generated C. Those tests install the
tester from a cached wheel, not from PyPI.

---

## Repository structure

```
campaigns/
  core_validation.yaml          Identical campaign for all four targets
configs/
  basic_ecu.yaml                TestLab config — CAN, Zephyr native_sim
  basic_ecu_doip.yaml           Workspace config — DoIP, Zephyr native_sim
  basic_ecu_freertos.yaml       TestLab config — CAN, FreeRTOS/QEMU
  basic_ecu_doip_freertos.yaml  Workspace config — DoIP, FreeRTOS+LwIP/QEMU
.github/workflows/
  compat.yml                    GitHub Actions — virtual + full matrix + compare
  conformance.yml               Nightly behaviour matrix (matrix/)
  cda.yml                       The real OpenSOVD CDA against basic_ecu_cda_demo (cda/)
  action-test.yml               The EDS conformance Action from a fresh directory (tests/action/)
action.yml, action/             The EDS conformance Action (see above)
cda/                            CDA job: pins, image, MDD fixture, expected values, checks
run_compat.sh                   One-command runner script
LICENSE                         MIT
```

`reports/` is in `.gitignore` — generated at runtime only.

---

## How it works

```
┌─────────────────────────────────────────────────────────────────┐
│  campaigns/core_validation.yaml  (identical for all targets)    │
└───────────────────────────────┬─────────────────────────────────┘
                                │ testlab-run
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌──────────────┐     ┌──────────────────┐     ┌────────────────────┐
│ basic_ecu    │     │ basic_ecu_doip   │     │ basic_ecu_freertos │  ...
│ Zephyr       │     │ Zephyr           │     │ FreeRTOS           │
│ native_sim   │     │ native_sim       │     │ QEMU Cortex-M4     │
│ CAN/vcan0    │     │ DoIP 192.0.2.1   │     │ CAN/vcan0          │
└──────┬───────┘     └──────────┬───────┘     └────────┬───────────┘
       │ JSON report            │ JSON report           │ JSON report
       └────────────────────────┼───────────────────────┘
                                ▼
                    testlab compare (cross-target)
                    testlab report  (HTML matrix)
```

Each ECU simulator is built from the same Xaloqi EDS C source — same UDS stack
(19 services), same AES-128-CMAC security. The transport layer (ISO-TP CAN or
ISO 13400-2 DoIP) and RTOS are the only variables. The campaign proves they
are externally indistinguishable at the UDS protocol level.

---

## Why this matters

Two separate reasons. They are stated separately because they rest on different
evidence, and conflating them would overstate both.

### 1. Variant portability

Automotive ECU software is validated on one hardware/OS combination and then
deployed to production variants that may differ in RTOS or connectivity.
This test suite provides continuous, machine-verifiable proof that the Xaloqi
EDS implementation behaves identically across all supported configurations.

### 2. Diagnostics validated without hardware — including inside a virtual guest

This is the part that matters if you are building on a virtualised or
software-defined-vehicle platform, and it is why this repository is more than a
protocol matrix.

**None of the three validated legs needs a board.** Two run Zephyr on
`native_sim` against real host transports — a real SocketCAN controller and a
real Ethernet bridge. The third runs a **real cross-compiled ARM firmware image
under emulation**, serving DoIP over an **emulated SMSC LAN9118 MAC**, with the
real lwIP socket binding and real driver bindings exercised above it. The guest
reads the MAC's `ID_REV` register back and CI fails the leg if the `netif up`
line is absent, so the driver genuinely reached its (emulated) hardware rather
than merely initialising.

That shape — a guest OS image, virtual hardware, a real diagnostic protocol over
a real socket, gated in CI — is the same shape as validating an ECU workload in a
guest domain on a hypervisor-partitioned platform. If your real-time domains run
Zephyr or FreeRTOS and your platform layer stops below diagnostics (as
general-purpose SDV reference platforms reasonably do), this is what the
diagnostic layer's validation can look like before any silicon exists.

**Two claims, two different strengths — do not merge them:**

| Claim | Strength |
|---|---|
| The three validated legs need **no hardware** | Holds for all three. Real transports and real driver bindings, no board. |
| The campaign is **reproducible by anyone, no credentials** | Holds for the `--virtual` quick check only — that is what the badge reflects. The real-transport legs need TestLab Pro in CI. |

And the boundaries, in full, in [`COVERAGE.md`](COVERAGE.md): **no silicon
target, no WCET evidence, no production Ethernet driver, no ISO 14229
conformance certification, and one of the four variants not validated at all.**
Read it before citing any of this as validation evidence.

Background on why a diagnostics layer is usually missing from these platforms in
the first place:
[Where does diagnostics fit in the AGL SoDeV stack?](https://xaloqi.com/blog/agl-sodev-diagnostics-gap)

---

## Behaviour matrix

A second nightly job runs the tester's behaviour checks against a pinned sample, one row per cell with the command
that reproduces it. See [`matrix/`](matrix/).

---

## A third-party tester: the OpenSOVD CDA

A third job runs a tester that isn't ours. The Eclipse OpenSOVD Classic Diagnostic Adapter loads the MDD made from
the example's own ODX description and reads the ECU over CAN. See [`cda/`](cda/).

| Target | Transport | Tester | Checked |
|---|---|---|---|
| `basic_ecu_cda_demo` | CAN (ISO-TP, vxcan) | OpenSOVD CDA, pinned commit, SOVD `/sovd/v1` | online; 4 DIDs decoded with our encodings; 2 faults with our texts and status |

---

## Core vs. Pro — what this repo needs

This repo tests the same six free UDS actions (session control,
SecurityAccess, DID read, DTC read/clear, TesterPresent) against all four
targets. What differs is the *transport* — and the free/Pro boundary
tracks **`--virtual` vs. any real transport, not CAN vs. DoIP**: the real
`socketcan` transport (what the CAN targets use via `--interface vcan0`)
is Pro-gated exactly like `doip` is.

| | Virtual (this repo's quick check, above) | All four `full-matrix` targets |
|---|---|---|
| Transport | in-process `VirtualBus` | real `socketcan` (vcan0) or real `doip` (TCP) |
| Package | `xaloqi-tester` (free, [PyPI](https://pypi.org/project/xaloqi-tester/)) | TestLab Pro |
| License | None | [TestLab Pro](https://xaloqi.com/testlab#pricing) |
| Reproducible by anyone | ✅ | Needs Pro |

Virtual validation (the badge above) runs on the free package with no
secret — that's the actual public, independently-reproducible claim this
repo makes. `full-matrix` and the cross-target `compare`/`report` step are
informational, `continue-on-error`, and use TestLab Pro in CI regardless
of target — same boundary as [`xaloqi-testlab-core`](https://github.com/Xaloqi/xaloqi-testlab-core#whats-in-pro).

### Known limitation: `full-matrix` isn't fully green

One leg remains blocked. Full detail, including why it is not closable in
this CI model at all, is in [`COVERAGE.md`](COVERAGE.md).

`full-matrix` legs are split into two tiers, and every run's **Matrix
summary** job prints the per-leg truth:

| Tier | Legs | Meaning |
|---|---|---|
| **verified** | `basic_ecu` (CAN/Zephyr), `basic_ecu_doip` (DoIP/Zephyr), `basic_ecu_doip_freertos` (DoIP/FreeRTOS, QEMU) | Currently passing. A failure here is a real regression and raises a loud CI error annotation. |
| **experimental** | `basic_ecu_freertos` (CAN/QEMU) | Known-blocked on missing infrastructure ([#3](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/3)) — no CAN controller is emulated at all, which is architectural rather than a missing driver. Reported honestly, not silently skipped. |

Every leg stays `continue-on-error` on purpose: `full-matrix` needs
`GH_PAT` for TestLab Pro, which a fork doesn't have, and the badge above
is this workflow's own badge — so letting a leg fail the run would make
the badge unreproducible for forkers and break the OD-14 boundary. Before
the summary job existed, that had a real cost: a run reported *success*
while three of its jobs were red, visible only by opening each one
([#2](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/2) sat
that way since at least 2026-08-25). The summary restores the signal
without moving the badge.

This doesn't affect the badge above, which is driven by
`virtual-validation` only. Two native_sim targets now build and run against real host bridges
instead of in-process loopback devices: `basic_ecu` (real CAN, `vcan0`,
[EDS#231](https://github.com/Xaloqi/EDS/issues/231)) and `basic_ecu_doip`
(real DoIP, `zeth`, [EDS#230](https://github.com/Xaloqi/EDS/issues/230) /
[#4](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/4)), both
fixed. `basic_ecu_doip_freertos` now runs a real FreeRTOS firmware image on
QEMU `mps2-an386` against an emulated LAN9118 Ethernet MAC
([EDS#267](https://github.com/Xaloqi/EDS/pull/267) /
[#7](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/7)) — the
lwIP stub named in #7 turned out to be the last of five blockers, the first
being that the firmware image was empty because nothing defined a vector
table. One gap remains, and it is architectural rather than a mystery: QEMU
emulates no CAN controller for these targets at all, so there is nothing for a
`vcan0` bridge to attach to
([#3](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/3)).
Tracking index: [#2](https://github.com/Xaloqi/xaloqi-compatibility-tests/issues/2).

---

## Related

- [Xaloqi TestLab Core](https://github.com/Xaloqi/xaloqi-testlab-core) — free, open-source campaign runner and UDS client used here
- [Xaloqi EDS](https://github.com/Xaloqi/EDS) — the ECU firmware this tests (open-core; runtime + examples are free, code generation is commercial)

---

## License

MIT — see [LICENSE](LICENSE). Campaign YAML, configs, and scripts are freely
reusable. The Xaloqi TestLab runner and EDS firmware are separately licensed.
