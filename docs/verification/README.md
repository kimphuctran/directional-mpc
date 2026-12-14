# Directional-MPC independent reproducibility kit

This kit runs the paper's unchanged experiment code from a fixed Git commit, preserves execution evidence and checks the resulting tables independently of `src/check.py`. It includes a quick verification workflow, a full numerical workflow and an optional hardware scope. The workflow is included in this repository. Read the dated [local verification record](evidence/2026-12-14-local/README.md) for completed local executions, and the [Actions page](https://github.com/kimphuctran/directional-mpc/actions/workflows/directional-mpc-verification.yml) for actual CI runs. Installing a workflow is separate from executing it.

The experiment is fixed to [commit `54c729d5955649dbc0014e24250f5b7a1696f9b4`](https://github.com/kimphuctran/directional-mpc/commit/54c729d5955649dbc0014e24250f5b7a1696f9b4). The runner verifies its commit, tree and tracked-file SHA-256 inventory, then uses `git archive` to create a fresh experiment copy inside the output directory. Your source checkout is not used as the experiment's writable working directory.

## 1. Prepare a clean local working directory

Use Linux, Bash, Git, GCC and Python 3.12. For the declared full-study profile, make CPython 3.12.16 and GCC 14 available. GitHub Actions configures these automatically. The source's compiler flags are preserved; never enable Python `-O` or `-OO`.

Run the following commands from the root of this repository. Keep the experiment checkout separate from this updated repository:

```bash
export PYTHONDONTWRITEBYTECODE=1
git clone https://github.com/kimphuctran/directional-mpc.git ../directional-mpc-source
git -C ../directional-mpc-source checkout --detach 54c729d5955649dbc0014e24250f5b7a1696f9b4
```

Keep output directories and virtual environments outside this kit and the source checkout. Every `--out` directory must be new or empty. Existing evidence is not overwritten.

## 2. Run the quick checks

No numerical Python packages are needed for this scope:

```bash
python3 -m unittest discover -s verify/tests -p test_harness.py -v
python3 verify/run.py --source ../directional-mpc-source --out ../dmcp-quick --mode quick --timeout-seconds 300
```

The equivalent wrapper command is an alternative; do not run it again against the populated output directory:

```bash
bash verify.sh quick ../directional-mpc-source ../dmcp-quick 300
```

A quick pass covers source integrity, the execution harness and the upstream seven-case scalar smoke test. It does not establish that the full numerical study has been reproduced.

## 3. Run the full numerical study

Confirm the interpreter version, create an isolated environment, install the pinned numerical dependencies and run the complete checker tests:

```bash
python3.12 -c 'import sys; assert sys.version_info[:3] == (3, 12, 16), sys.version'
python3.12 -m venv ../dmcp-venv
source ../dmcp-venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r verify/requirements-linux-py312.lock
python -m pip check
gcc --version
python -m unittest discover -s verify/tests -v
python verify/run.py --source ../directional-mpc-source --out ../dmcp-full --mode full --timeout-seconds 18000
```

Alternatively, after activating the environment:

```bash
bash verify.sh full ../directional-mpc-source ../dmcp-full 18000
```

The numerical run performs the smoke test, the original `study` pipeline, additional original audits, figure checks, the original checker and the independent table checker. Native experiments run sequentially within their fresh snapshot. Installation or experiment failures remain failures; expected counts are never inserted as observations.

The numerical lock pins package versions and wheel SHA-256 values for Linux x86-64, CPython 3.12. The runner also compares the six direct dependencies against the original requirements. The separate `constraints.txt` is a version-only fallback for experiments outside this target, not an equivalent hash-verified installation. Such a fallback uses `pip install -c verify/constraints.txt -r ../directional-mpc-source/requirements.txt` and needs separate validation.

The declared source environment used GCC 14.2.0; Actions selects major version 14 and records the actual patch. Select your installed GCC 14 as `gcc` on `PATH`. Compiler, BLAS and machine differences can affect strict counts and timings; investigate discrepancies without automatically relaxing thresholds.

### Optional hardware scope

In the same virtual environment, install the additional upstream RTL dependencies and choose a new output directory:

```bash
python -m pip install -c verify/constraints.txt -r ../directional-mpc-source/rtl/requirements.txt
python verify/run.py --source ../directional-mpc-source --out ../dmcp-full-hardware --mode full-hardware --timeout-seconds 18000
```

RTL tools are version-pinned separately, outside the numerical wheel lock. This scope includes simulation, synthesis and routing, not physical-board programming or power measurements.

## 4. Read the execution evidence

| File in the run directory | Meaning |
| --- | --- |
| `run.json` | Actual stage status, exit codes, scope and source identity |
| `SUMMARY.md` | Human-readable execution summary |
| `independent-check.json` | Expected and observed values for individual criteria; created when that checker runs |
| `logs/` | Captured output from attempted stages |
| `provenance/` | Environment, versions, checker/runner identity and source lock |
| `source/results/` | Newly generated experiment data |
| `source/article/` | Six expected PDFs: `bisector`, `rate`, `learning`, `time`, `paths` and `blocking` |
| `SHA256SUMS` | Inventory of the run's retained files |

The figure gate checks the expected filenames, PDF signatures and nonempty files; it is not a visual-quality assessment. `not_run`, timeout, interrupted and failed stages cannot support a passed reproduction claim. Hardware has a separate status from the numerical study.

Expected values—including 288,000 references and 26,585 early decisions—are an oracle in `verify/expected_criteria.json`, not execution evidence. [The criteria audit](CRITERIA_AUDIT.md) explains the original checks, their omissions and the additional data-integrity checks.

## 5. Verify and archive a completed or failed run

Archive evidence even when the experiment exits with an error. Do not edit the sealed run first:

```bash
python3 verify/integrity.py check ../dmcp-full
python3 verify/archive_run.py --run-dir ../dmcp-full --output-dir ../dmcp-export --label full
(cd ../dmcp-export && sha256sum -c directional-mpc-full.tar.gz.sha256)
mkdir ../dmcp-unpacked
tar -xzf ../dmcp-export/directional-mpc-full.tar.gz -C ../dmcp-unpacked
python3 verify/integrity.py check ../dmcp-unpacked/directional-mpc-full
```

The archive contains a `run/` directory with generated data, plots, binaries, logs and provenance. Tracked upstream input files are omitted from this export; retrieve them from the repository and commit in `run/EXPORT.json`, using `provenance/source.lock.json` for their hashes. The local run remains unchanged. The DAQP licence is retained in `provenance/third-party-licenses/DAQP_LICENSE.txt` when present.

`provenance/original-full-run.SHA256SUMS` preserves the historical inventory before omission; do not check it against the reduced export. The regenerated `run/SHA256SUMS` covers the files actually exported, and the outer inventory covers the whole bundle. The archive checksum and GitHub's `artifact-digest` cover different byte sequences. Hashes establish integrity, not scientific correctness; timestamps and timings can change them between runs.

## 6. Use GitHub Actions

The workflow is installed at `.github/workflows/directional-mpc-verification.yml`. It performs quick checks on pushes and pull requests. In **Actions → Directional-MPC independent verification → Run workflow**, select `full` or `full-hardware`. Each full job follows a successful quick job. The harness is checked out from the event revision; the experiment code is separately checked out at the fixed 12 December paper commit. Later edits to scientific code on `master` do not silently change the target of this workflow. Updating that target requires a new source lock, criteria review and execution evidence.

Logs and artifacts are retained after ordinary failures, with unique names and a requested 30-day retention. Download evidence before expiration. Hard cancellation or runner loss can prevent upload; see [workflow design](workflow-design.md) for limits and source links.

The kit independently validates stored tables and execution provenance while using the original solver and audit implementations. It is not an independent implementation or proof of the control algorithm, nor a whole-system safety certification. Upstream files retain their existing notices; this package grants no new licence to upstream material.
