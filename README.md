# Directional certificates for early actuator decisions in constrained predictive control

This repository accompanies the study by Kim Phuc Tran. The controller solves a continuous quadratic programme, then quantises its first input. An intermediate iterate can determine the command before the full sequence converges. The test compares the candidate with each admissible rival. If any margin is non-positive, the test abstains.

The examples use synthetic steering, joint steering and yaw moment, and aircraft pitch data. The models are intended for offline experiments. The pitch subsystem omits other flight dynamics. The steering examples do not represent a complete vehicle.

## Results dashboard

[Open the offline dashboard](docs/results-dashboard.html) after cloning or downloading the repository. The report runs in a local browser without a server.

![Running results dashboard](docs/images/interface.webp)

The numerical audit dashboard reads the independent check record from 14 December 2026: 99 passes, zero failures, and 26,585 early interval-box certificates among 288,000 reference cases. The hardware stage was not executed in this record.

```bash
python -m pip install matplotlib
python docs/plot_verified_results.py
```

[Audit figure](docs/images/numerical-audit.png) · [Independent check record](docs/verification/evidence/2026-12-14-local/full/independent-check.json)

## Quick check

Run from the root of a working copy on Linux with Bash and GCC.

```sh
bash reproduce.sh smoke
```

This compiles the interval verifier and tests seven scalar cases with known solutions, including an exact tie, an incorrect command and an infeasible witness. It needs no Python packages or saved results.

## Numerical study

Use CPython 3.12 and a BLAS installation. The reported timings used CPython 3.12.16 and GCC 14.2.0 on x86-64. The checks assume IEEE binary64, gradual underflow and round-to-nearest. Leave Python assertions enabled and keep the compiler flags in the build scripts.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash reproduce.sh study
```

The study builds the native programs, generates the scenarios, fits and freezes the initialisers, runs the benchmarks and audits, then writes tables to `results/` and six vector plots to `article/`. It finishes by checking numerical agreement. No external dataset is needed. A rerun overwrites the corresponding outputs. Run one job at a time because the native benchmarks share temporary files.

| Command | Scope | Inputs |
| --- | --- | --- |
| `bash reproduce.sh blocks` | Paired-tail plans, matched controls, two timing passes and interval audit | Fresh checkout |
| `bash reproduce.sh check` | Model hashes, decision counts, agreement and margins | Study results |
| `bash reproduce.sh audit` | Recompute reference and early-decision checks | Study results |
| `bash reproduce.sh figures` | Regenerate the six plots | Study results |
| `bash reproduce.sh hardware` | Export, simulate, synthesise and route the scalar verifier | Additional packages below |
| `bash reproduce.sh all` | Hardware and numerical study | Both sets of packages |

Near a quantisation boundary, changes in solver or floating-point behaviour may affect the strict count checks. Inspect the offending case before changing any tolerance. Native timings include numerical fallback on abstention. The independent audit runs outside the timing loop. Timings depend on the machine, compiler, BLAS and operating-system load.

## Inspect a decision

After a study run, the following example displays all admissible rivals for a single steering query. Each margin equals separation plus shift minus half the radius minus the rounding guard. The smallest margin determines whether the command is certified.

```python
import pandas as pd

log = pd.read_csv("results/explanations.csv.gz")
case = log.loc[(log["kind"] == "road") & (log["index"] == 242)]
print(case[["step", "code", "rival", "margin", "accepted", "reference"]])
```

The field `envelope` records a separate check for input and coefficient error. A certified command agrees with the quantised first action of the specified continuous problem. This does not establish safety of the entire trajectory.

## Experiment files

| Question | Entry points | Outputs in `results/` |
| --- | --- | --- |
| How are the plants and reference commands generated? | `src/plant.py`, `src/models.py`, `src/scenarios.py`, `src/main.py` | `episodes.csv`, `*_hold.npz` |
| How are int8 coefficients selected and frozen? | `src/learn.py`, `src/trials.py` | `validation.csv`, `*_fit.npz`, `freeze.json`, `boxes.csv` |
| What caused a stop or abstention? | `src/explain.py`, `src/box_audit.py`, `src/audit.py` | `explanations.csv.gz`, `interval_box.csv`, `paired.csv` |
| How do multipliers and actuator limits affect certification? | `src/slew.py`, `src/metric.py`, `src/tie.py`, `src/geometry.py` | `rate.csv`, `metric.csv`, `exact_tie.json`, `edges.csv`, `value.csv` |
| What does the verifier cost? | `src/native.py`, `native/core.c` | `native.csv.gz`, `repeat.csv.gz`, `long_check.csv` |
| Which reduced plans pass the full-horizon test? | `src/blocks.py`, `native/blocks.c`, `src/blocks_control.py`, `src/block_audit.py` | `blocks.csv.gz`, `blocks_repeat.csv.gz`, `matched.csv.gz`, `block_check.csv` |
| What happens outside the nominal model? | `src/roadset.py`, `src/stress.py`, `src/govern.py`, `src/sensitivity.py`, `src/tires.py` | `roadset.json`, `stress.csv`, `governor.csv`, `followup.csv`, `tyres.csv` |

For the primary box comparison, select `tag == "loop"` and `bits < 8`. For the slew study, select `group == "fresh"`. Query and episode indices start at zero. Samples from a single trajectory are dependent.

In the block timing files, modes 0–3 denote full DAQP, unchecked reduced DAQP, directional verification with fallback and gap verification with fallback. Filter for `mode == 2` and `fold == 0` to count each query once. A positive `step` records acceptance. A blank lift margin in `block_check.csv` records abstention. For timing distributions use all four folds and divide `ns` by 1,000 for microseconds. The paired bootstrap first takes the median for each query.

In the native, repeat and matched timing files, modes 0–4 denote direct DAQP, a fixed iteration budget, adaptive stopping, the gap bound and a short probe. The last four modes use numerical fallback.

## Hardware experiment

With the numerical environment active, run

```sh
python -m pip install -r rtl/requirements.txt
bash reproduce.sh hardware
```

The script generates `rtl/box_gate.v` from `rtl/engine.py` and writes `results/rtl.csv`, `results/ecp5.json`, `rtl/synth.log` and `rtl/route.log`. The target is an ECP5 device without board pin constraints. The experiment covers one scalar verifier. It does not program a board or measure power or worst-case execution time. Once the hardware reports exist, `check` validates them alongside the numerical results.

## Solver

The C sources in `native/daqp/` come from DAQP 0.12.0 and retain the [upstream MIT licence](native/daqp/LICENSE). The source distribution has SHA-256 `96a1e45a42d04c0984c891761f4fae2c5c6e606469379a42066c6f77f79d488f`. The Python and C implementations use the same primal and dual tolerances and iteration cap.

## Independent reproducibility checks

The [verification workflow](.github/workflows/directional-mpc-verification.yml) adds quick checks on pushes and pull requests, with manual `full` and `full-hardware` scopes. It checks out the harness from the event revision and the experiment from the fixed paper commit `54c729d5955649dbc0014e24250f5b7a1696f9b4`. Changes to this branch do not silently change that scientific snapshot.

The runner verifies all 73 source-file hashes, executes experiments in a fresh snapshot, runs the original and separate table checkers, and preserves status, logs, artifacts and SHA-256 manifests. The [usage guide](docs/verification/README.md), [Vietnamese guide](docs/verification/HUONG_DAN_VI.md) and [criteria audit](docs/verification/CRITERIA_AUDIT.md) explain the scopes and expected results.

The dated [local execution record](docs/verification/evidence/2026-12-14-local/README.md) reports a completed numerical study, 99 independent checks passed, and 39 verifier tests passed. Hardware was not run in that local record. Read the [Actions runs](https://github.com/kimphuctran/directional-mpc/actions/workflows/directional-mpc-verification.yml) separately for CI status; a quick pass does not establish a full numerical or hardware reproduction.
