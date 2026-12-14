# GitHub Actions design and evidence boundaries

This document describes the workflow installed in this repository. It is a design document, not a report of a completed CI run. The harness revision and fixed scientific snapshot are checked out separately, even though both are hosted in the same repository. See the Actions page for actual executions and the dated local evidence for the earlier completed numerical study.

## Installation and triggers

The workflow file `.github/workflows/directional-mpc-verification.yml` and the complete `verify/` directory are at the root of this repository. The workflow runs its `quick` job on pushes and pull requests. In the Actions tab, **Run workflow** offers three scopes:

| Scope | Behaviour |
| --- | --- |
| `quick` | Check source identity and run the seven-case C smoke test plus the kit's independent quick checks. It does not generate or validate the complete numerical study. |
| `full` | Run quick checks, then regenerate the numerical study, run audits and evaluate the original and independent checkers. |
| `full-hardware` | Run quick checks, then the numerical study and the additional RTL simulation, synthesis and routing scope. |

The full job depends on the quick job succeeding. Each job has a fresh checkout. This preserves the source's requirement that native benchmarks sharing temporary files run sequentially within a checkout.

The manual trigger must first exist on the default branch. Once installed, the user can launch it through GitHub's UI or CLI. These commands illustrate future user-initiated runs; they have not been executed as part of producing the kit:

```bash
gh workflow run directional-mpc-verification.yml -f mode=quick
gh workflow run directional-mpc-verification.yml -f mode=full
gh workflow run directional-mpc-verification.yml -f mode=full-hardware
```

## Source and action identity

The kit checkout is separate from the experiment checkout. The latter is fixed to:

```text
kimphuctran/directional-mpc
54c729d5955649dbc0014e24250f5b7a1696f9b4
```

Before dependency installation or experiment execution, the workflow compares `git rev-parse HEAD` with that commit and checks for tracked-file changes. The runner performs the additional file-lock verification and creates its own experiment snapshot. Neither the live `master` branch nor a newly updated release tag substitutes for the audited commit.

All three action revisions below were resolved through the official repositories' Git ref endpoints on 14 December 2026. Each ref resolved directly to a commit object. Their `action.yml` files were also read at those exact commits.

| Action | Release annotation | Pinned commit |
| --- | --- | --- |
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | `v7.1.0` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |

The workflow requests `contents: read` only, disables persisted checkout credentials and has no publishing, commit, push, comment or pull-request operation.

## Numerical environment

Both jobs request CPython 3.12.16 and x86-64 on `ubuntu-24.04`. The quick job uses the runner's default compiler and runs only the standard-library harness tests plus the smoke checks; it does not install numerical packages or reconstruct the complete numerical environment. The full job installs GCC 14 and places a local `gcc` symlink in the job's `.tools` directory, because the upstream build scripts invoke `gcc` directly. It does not change system alternatives. A subsequent step verifies that `gcc` actually resolves to major version 14.

The full job creates a fresh virtual environment, then installs `verify/requirements-linux-py312.lock` with `--require-hashes --only-binary=:all:`. This lock contains exact versions and wheel SHA-256 values for the numerical dependencies on Linux x86-64, CPython 3.12. A fresh environment avoids treating previously installed global packages as verified downloads. The runner separately checks the original six numerical version pins from the immutable source's `requirements.txt`. The `full-hardware` scope additionally installs that commit's `rtl/requirements.txt` with `verify/constraints.txt`; these RTL packages are separately version-pinned and are not covered by the numerical wheel-hash lock.

Installation uses `pipefail`, and pip/apt output is captured so a failed installation remains a failed job with evidence. After installation, the full job runs both the harness tests and the independent checker tests before starting the study. Python assertions remain enabled. The upstream floating-point compiler flags are preserved. Numerical thread counts are one, and plotting uses the non-interactive Agg backend.

The workflow records actual versions and does not claim that a runner label freezes the full operating-system image. Ubuntu image revisions, GCC patch versions and hardware may vary. The numerical lock covers its declared wheel target only; the fallback version-constraint profile and optional hardware dependency installation do not provide the same hash coverage. Resolver metadata used to construct a lock is distinct from evidence of a completed clean installation; see the dated local evidence record for the checks actually performed before integration. A fresh hosted runner is not a bit-for-bit match for the author's machine. Strict count deviations remain visible failures to investigate, without automatic adjustment of expected counts or tolerances. Timing values remain observations; they are not required to equal reported machine timings.

## Failure preservation and run states

Bootstrap metadata is written before checkouts and installations. It starts with `status: not_run`. The requested source SHA in this metadata is a declared target, while `source-identity.log` records the subsequently observed commit. Dependencies, verification and the original source commands fail normally when their exit status is nonzero. No `continue-on-error` turns a failed experiment into a successful job.

After an ordinary failure, `if: always()` steps collect workflow-step outcomes, finalise checksums and upload evidence. If installation fails, the experiment runner is skipped and the archiver receives a missing run directory; this is reported as an unexecuted run. If even the kit checkout fails, the independently checksummed `ci-logs/` directory is uploaded without claiming an experiment archive exists. An artifact upload proves only that evidence was saved; inspect the run status and individual criteria to assess the experiment.

The quick runner has a 300-second deadline inside a 20-minute job. The full runner has an 18,000-second deadline inside a 345-minute job. The gap allows installation, cleanup and evidence upload. GitHub-hosted jobs currently have a six-hour execution limit. Runner loss, hard job cancellation or an exhausted job deadline can prevent collection and upload despite `always()`. A timeout is an incomplete run, not a passed study.

## Archives, checksums and retention

Each job uploads an artifact whose name includes the scope class, run ID and attempt. The `full-hardware` scope uses the `full` artifact-name prefix; its exact selected scope is recorded in the metadata. Artifacts contain the packaged run from `dist/quick/` or `dist/full/`, plus loose bootstrap and installation logs under `ci-logs/` for diagnostics even if packaging fails. The archiver also includes these logs when it can create the run archive.

The collector verifies the original run's `SHA256SUMS`, when present, before copying any evidence. Only its temporary export copy is changed. Paths listed in `run/provenance/source.lock.json` are omitted under `run/source/`, after rejecting unsafe paths and preserving the DAQP licence in `run/provenance/third-party-licenses/DAQP_LICENSE.txt`. Generated results, article figures and compiled binaries remain. `run/EXPORT.json` records the source repository, commit, omitted files and manifest roles. The local source checkout and complete run directory remain unchanged.

The original copied inventory is preserved as `run/provenance/original-full-run.SHA256SUMS`: it documents the complete pre-export run and includes inputs intentionally absent from the export. It is not the checksum list to validate against the reduced archive. A new `run/SHA256SUMS` covers the exported run, followed by the outer bundle inventory. Early setup failures without a source lock retain the normal missing-run fallback.

The requested retention is 30 days, subject to repository or organisation limits. For a permanent scientific record, download the run archive and its checksums before expiration. `include-hidden-files` is false and upload failure occurs when no evidence files can be found. The workflow does not upload the `.git` directories or environment variables wholesale.

Three distinct checksums may be present:

1. `SHA256SUMS` inside the evidence covers individual files.
2. The archive checksum covers the exported run archive's exact bytes.
3. GitHub's `artifact-digest` covers the artifact transported by the upload action and is displayed in the job summary.

These are not interchangeable. The verified upload action's output is named `artifact-digest`. It is only available after upload and therefore is written to the job summary, not retroactively inserted into the already uploaded archive. Check the loose diagnostic logs after downloading with:

```bash
cd ci-logs
sha256sum -c SHA256SUMS
```

Use the main README's archive verification instructions for the packaged experimental run. File digests check that data have not changed. Numerical checks evaluate the enumerated scientific assertions. Neither a digest nor a green smoke test alone establishes reproduction of the complete paper. Compression headers, timestamps, environment metadata and measured runtimes can make binary hashes differ between otherwise valid reruns.

## Primary sources

- [Audited source script](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/reproduce.sh)
- [Audited original numerical checker](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/src/check.py)
- [Audited environment and usage README](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/README.md)
- [Checkout release ref](https://api.github.com/repos/actions/checkout/git/ref/tags/v7.0.1)
- [Setup Python release ref](https://api.github.com/repos/actions/setup-python/git/ref/tags/v7.1.0)
- [Upload Artifact release ref](https://api.github.com/repos/actions/upload-artifact/git/ref/tags/v7.0.2)
- [Upload action inputs and outputs at the pinned commit](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/action.yml)
- [GitHub: manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
- [GitHub: store and share data with workflow artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data)
- [GitHub: Actions execution limits](https://docs.github.com/en/actions/reference/limits)
- [GitHub: secure use and action revision pinning](https://docs.github.com/en/enterprise-cloud@latest/actions/reference/security/secure-use)
