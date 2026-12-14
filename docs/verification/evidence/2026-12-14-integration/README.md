# Local integration checks, 14 December 2026

These checks were performed in the prepared integration checkout before publication. They are separate from the earlier full numerical study and from GitHub Actions executions.

The 39 verifier tests passed. A new quick run passed against the fixed paper commit. The integrated YAML and its 14 Bash blocks passed static validation. Exact code and workflow hashes are recorded here. No full numerical or hardware rerun was performed for this documentation and workflow integration; the executable verifier code is identical to the validated standalone kit.

For actual CI status after publication, inspect the repository Actions runs. The local `not_run_at_prepublication_validation` value remains a dated historical statement.

Verify this compact record from the repository root:

```bash
python3 verify/integrity.py check docs/verification/evidence/2026-12-14-integration
```
