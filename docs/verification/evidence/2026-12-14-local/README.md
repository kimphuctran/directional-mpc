# Local verification record, 14 December 2026

This is a dated record of the local run completed before GitHub integration. It is not a GitHub Actions execution or a hardware result. The scientific source was commit `54c729d5955649dbc0014e24250f5b7a1696f9b4`.

| Scope | Recorded result |
| --- | --- |
| Seven scalar smoke cases | Pass |
| Full numerical study and repeated original audits | Pass |
| Original checker after the repeated audits | Pass |
| Separate table checker | 99 passed, 0 failed |
| Final verifier test suite | 39 passed |
| Six figure files | PDF signatures and nonempty files checked |
| Hardware | Not run |
| GitHub Actions during this historical local run | Not run |

The full run lasted 3,809.871451 seconds. See [the full run status](full/run.json), [per-criterion expected and observed values](full/independent-check.json), [logs](full/logs), [environment and executed code](full/provenance), [quick status](quick/run.json) and [verifier test log](preparation-validation/unit-tests.log). The Vietnamese preparation report is [here](DELIVERY_REPORT_VI.md).

This folder contains compact reports, logs and provenance. The generated numerical data, binaries and six plots remain in the full preparation archive delivered separately; its SHA-256 is recorded alongside the quick archive checksum. Those two sidecars identify the separate archives and cannot be verified without obtaining the corresponding archive files. Future GitHub runs upload their generated data and plots as workflow artifacts.

`preparation-validation/workflow-static.json` describes the original standalone workflow, before its introductory comments were adapted for integration. It is historical evidence, not the hash of the integrated YAML. Other preparation records retain their original semantics. The full run preserves the exact runner and checker that executed; later wrapper refinements were covered by the final verifier tests.

The local Python environment had access to existing runtime packages and used the exact six direct dependency versions. Dependency resolution and hash-mode dry runs succeeded; a clean installation using all 16 wheel hashes was not performed for this historical run. CI creates a fresh environment. Timing observations came from a shared preparation environment and are not portable performance guarantees.

The inventory `SHA256SUMS` in this folder covers this compact published record, not the separately delivered archives or the entire repository. From the repository root, verify it with:

```bash
python3 verify/integrity.py check docs/verification/evidence/2026-12-14-local
```

Source code, original thresholds and seeds were not changed during the local study. Independence here concerns execution orchestration and result validation; the solver and numerical audits remain the original implementation.
