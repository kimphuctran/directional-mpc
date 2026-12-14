# Directional-MPC: audit of the published verification criteria

## Scope and evidence status

This document records **expected criteria obtained from source inspection**, not results of a numerical run. Every number below is a target, a bound, or a cardinality derived from the pinned generators. Read the execution evidence produced by the verification kit to determine which checks have actually run and passed.

The inspected revision is [`54c729d5955649dbc0014e24250f5b7a1696f9b4`](https://github.com/kimphuctran/directional-mpc/commit/54c729d5955649dbc0014e24250f5b7a1696f9b4), committed on 12 December 2026 at 20:47:42 UTC (21:47:42 Europe/Paris). Its commit message is “Add directional MPC experiments, interval audits and fixed-point verifier”. The verification target must remain this full commit identifier; `master` is a mutable reference.

The source files inspected have these SHA-256 values:

| File | SHA-256 |
| --- | --- |
| `reproduce.sh` | `144f1a502c86a65c764ad0a1da703e2d9fbf61db0814f5e5afd7957c1fc3c637` |
| `src/check.py` | `475278b3005f005d759d5997deed68534bbb96e03e20247fabe69cc55865e438` |
| `requirements.txt` | `5dc513500882184e99b84178a428ec212c47b48e0848e35598a3e83ee8a141fa` |
| `tests/box_test.c` | `d181b7bcdbe73e1764eccd1804e696ee28a44fb0d303b8b00c4a1b4bc87ca98d` |

These are source-file identities, not expected hashes of generated numerical results.

## What the upstream entry points establish

The [pinned `reproduce.sh`](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/reproduce.sh) has distinct scopes:

| Command | Work performed | Appropriate claim on success |
| --- | --- | --- |
| `bash reproduce.sh smoke` | Compile and run seven analytic scalar interval-verifier cases. No Python packages or numerical-study data. | The seven analytic smoke cases passed. |
| `bash reproduce.sh blocks` | Build native code; two block-timing passes; matched controls; bootstrap summaries; block interval audit. | The block subsystem ran. The full numerical study has not been established by this command. |
| `bash reproduce.sh study` | Build; block subsystem; fit; trials; explanations; box audit; slew; roadset; stress; governor; sensitivity; tyres; geometry; two native timing passes; additional audits; figures; `src/check.py`. | The numerical study ran and its terminal checker passed, subject to all recorded logs and validation details. Hardware is excluded unless hardware files were already present. |
| `bash reproduce.sh audit` | Recompute block, box, and additional numerical audits using existing study products. | Existing study products were re-audited. This command does not regenerate the entire study. |
| `bash reproduce.sh check` | Read previously generated results and execute `src/check.py`. | The supplied result tables satisfy its assertions. This alone does not establish that the experiment was regenerated. |
| `bash reproduce.sh hardware` | Build; generate hardware sample; export and simulate RTL; synthesise and route ECP5 design. | Hardware generation and simulation/synthesis/routing commands ran. This branch exits before `src/check.py`; a subsequent checker must be run. |
| `bash reproduce.sh all` | Hardware followed by numerical study and final checker. | Both scopes ran if all stages and checks completed. |

Run the numerical and hardware branches in a fresh isolated copy. The script reuses output filenames and the native code shares temporary files. Reusing an output directory can introduce stale evidence, and concurrent runs inside one source tree can overwrite each other's files. The kit should record each subprocess exit status and preserve partial results and logs when one fails.

## Complete numerical targets in `src/check.py`

The following table maps to the [pinned checker](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/src/check.py). Conditions retain upstream semantics. Structural checks added by the independent checker should be identified separately.

| Family | Input and filter | Expected condition |
| --- | --- | --- |
| Frozen coefficients | `freeze.json` and each listed `<kind>_fit.npz` | SHA-256 of every listed file equals its manifest value. |
| Interval audit | `interval_box` | Sum `references` = **288,000**; sum `early` = **26,585**. |
| Box consistency | `boxes`, `method == 'hinge'`, `tag == 'loop'` | Sum `passed` equals interval-audit early total. |
| Primary box comparison | Same, with `bits < 8` | Sum `passed`: **road 3,597; air 14,541; pair 3,689**. |
| Reference agreement | `reference_check` | Sum `pass0` = **288,000**. |
| Explanation coverage | `explanations` | **2,860** distinct `(kind,index)` decisions. |
| Explanation decomposition | Every explanation row | `separation + shift - half_radius - guard` agrees with `margin` using `np.allclose(..., atol=1e-10)`. |
| Explanation minimum | Every explanation row | Minimum `margin` within `(kind,index)` agrees with `minimum` using the same tolerance. |
| Slew correctness | `rate`, `group == 'fresh'`, `memory == 6`, `step == 40` | No nonzero `errors`. |
| Slew acceptances | Same filter; aggregate by `method` | `full_shared` **8,980**; `full_drop` **20,372**; `full_cd` **20,574**; `optim_gap` **7,852**. |
| Accepted non-KKT plans | Same filter; `method == 'full_cd'` | Sum `nonkkt` = **20,141**. |
| Accepted distant plans | Same filter; `method == 'full_cd'` | Sum `plan_far` = **16,270**. |
| Exact tie | `exact_tie.json` | `ref == 64`. |
| Native agreement | All rows of `native`, `repeat`, `matched` | `code == reference` and `code != -999` everywhere. |
| Long references | `long_check` | Sum `verified` = **1,536**. |
| Block population | Each of `blocks`, `blocks_repeat`; `mode == 2`, `fold == 0` | Exactly **6,144** rows. |
| Unchecked reduction mismatch | Same block slice | Exactly **5** `raw != reference`; none has `step > 0`. |
| Protected block modes | All block rows with `mode != 1` | `code == reference` everywhere. The unchecked reduced mode 1 is intentionally excluded. |
| Directional block acceptances | Block slice, by `N = 32,64,128` | Sum `step` = **1,521; 1,737; 1,860**. |
| Active-constraint acceptances | Same, `stateactive > 0` | Sum `step` = **1,000; 1,171; 1,281**. |
| Normal-only comparator | Block slice, by `N = 32,64,128` | Sum `normal` = **237; 983; 1,220**. |
| Gap comparator | Same | Sum `gap` = **54; 815; 1,128**. |
| Accepted distant block plans | Same block slice | Count of `(step > 0) & (plan_diff > 1e-4)` = **5,110**. |
| Block interval margins | `block_check` | **6,144** positive `reference` margins; **5,118** positive `lift` margins. |
| Matched adaptive stopping | `matched`, `mode == 2`, `fold == 0`, `stateactive > 0`; by `N = 32,64,128` | Count of `step > 0` = **35; 32; 30**. |
| Governor test departures | `governor`, `split == 'test'`; sum `exc` by tag | `original` **52**, `mixed` **52**, `yaw` **70**, `gov` **1**, `both` **1**. |
| Follow-up departures | `followup`; sum `exc` by `(tag,budget)` | `('gov',1.6)` **0**, `('gov',1.8)` **0**, `('gov',2.0)` **1**, `('original',2.0)` **105**. |
| Roadset bound | `roadset` | Maximum absolute `error` **< 0.125** and maximum absolute `proxy` **< 1.403**. Both inequalities are strict. |
| Low-friction circle test | `tyres`, `level == 'low'`, `tag == 'circle'` | Sum `depart` = **3**. |

### Counts refer to different populations

The 288,000 references are generated by **3 plant kinds × 5 bit depths × 2 seeds × 80 episodes × 120 samples**. They include unconstrained and constrained reference queries. There are 30 `(kind,bits,seed)` groups of 9,600 queries. These are temporally related samples within synthetic episodes; they are not 288,000 independent real-world trials. See [`src/main.py`](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/src/main.py), [`src/box_audit.py`](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/src/box_audit.py) and [`src/audit.py`](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/src/audit.py).

The 26,585 early acceptances cover all five bit depths `[2,3,4,5,8]`. The primary 2–5-bit totals sum to **21,827**, leaving **4,758** early acceptances in the 8-bit groups. The 2,860 explanations cover only the constrained held-out 4-bit cases at seed 660151. They are a different population and must not be used as the denominator for the 26,585 total.

The block acceptance totals sum to **5,118**, matching the positive lifted margins. The remaining **1,026** of 6,144 block cases abstain. A blank `lift` cell is an intentional abstention marker, so a blanket “reject all NaN cells” rule would be incorrect for that column. The five unchecked-reduction mismatches must all occur outside accepted directional cases. None of these aggregate identities alone proves per-case correspondence; an independent checker should join on `(N,seed,index)`.

### Margin tolerance is not purely absolute

The two `allclose` calls specify `atol=1e-10` but leave the NumPy default `rtol=1e-5`. Their comparison is effectively `abs(actual - expected) <= 1e-10 + 1e-5 * abs(expected)`, subject to NumPy handling of non-finite values. This is documented in the [NumPy 2.3 `allclose` reference](https://numpy.org/doc/2.3/reference/generated/numpy.allclose.html). Preserve this tolerance in the independent reproduction checker. Report maximum absolute and relative residuals as diagnostics if useful; do not silently tighten the published acceptance rule and then describe the result as an upstream failure.

## Hardware is a separate, optional verification scope

If either `results/rtl.csv` **or** `results/ecp5.json` exists, the upstream checker attempts the hardware section and effectively requires both. If neither exists, it prints “Hardware checks skipped” and can still print “Numerical count and agreement checks passed.” A successful numerical study therefore does not imply a hardware result.

| Hardware input | Expected criterion |
| --- | --- |
| `rtl.csv` | Exactly **687** rows. |
| First 516 rows of `rtl.csv` | Sum `accepted` = **275**. |
| Every RTL row | `clocks == 290`. |
| RTL rows with a non-null `reference` and `accepted == 1` | `candidate == reference`. |
| `ecp5.json` | The first entry in `fmax` has `achieved > 10` (MHz, as reported by nextpnr). |

The [RTL generator](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/rtl/engine.py) constructs 516 constrained archived cases plus 96 random cases plus 75 boundary cases, making 687. The first 516 should have reference commands; the additional 171 intentionally do not. It compares all RTL accept/reject answers against a Python integer arithmetic implementation during simulation. The table checker does not rerun this comparison by itself.

Hardware generation targets an ECP5 with no board pin constraints. The run is simulation, synthesis and placement/routing evidence for one scalar verifier. It is not a board measurement, a power measurement or a worst-case execution-time bound. [`rtl/map.sh`](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/rtl/map.sh) uses `--timing-allow-fail`; the post-run `achieved > 10` assertion is consequently material. A partial hardware attempt must be reported as failed or incomplete, not silently relabelled skipped.

## Gaps a separate verification layer should cover

1. **Empty or incomplete manifests.** The `freeze.json` loop accepts an empty object vacuously. Require exactly the expected model kinds `road`, `air`, `pair`, valid SHA-256 strings and the corresponding files. Verify paths against that allowlist. The manifest is regenerated after fitting, so it establishes within-run integrity, not equality to independently published model hashes.

2. **Missing rows, duplicates and labels.** Several assertions compare aggregates only. Require nonempty tables, explicit columns, unique keys, expected group labels, expected row populations and numeric domains. `native` and `repeat` agreement can hold for an empty table with valid headers. Group sums can ignore missing numeric cells. An independent checker should fail closed on missing values except where the generator deliberately uses them.

3. **Implicit group order.** The block and follow-up checks compare `.tolist()` results without checking labels. Bind values to the explicit horizons and `(tag,budget)` keys shown above. A table with relabelled groups should not pass by preserving aggregate order.

4. **Boolean versus iteration semantics.** In block files, `step` is an acceptance flag, so its values must be 0 or 1. In native, repeat and matched files, `step` records a successful iteration count and must be interpreted using `step > 0`. Do not sum those iteration counts as acceptances.

5. **Per-case relationships.** Check that every accepted block case has a positive, finite lifted margin; every abstention has a blank lift; the raw-mismatch flags agree with the corresponding records; repetition passes contain the same query identities. Duplicate rows cannot be allowed to stand in for missing cases.

6. **Stale and ambiguous outputs.** `tab()` prefers an uncompressed `.csv` over `.csv.gz`. If both exist, it silently ignores one. Use a fresh run directory and reject ambiguous table pairs. The tie file is written only on the exact-tie path; stale files must not be carried into a new run.

7. **Conditional hardware coverage.** Record an explicit hardware status: not requested, not run, passed, failed or incomplete. Validate the first-516 reference population and the 171 synthetic cases rather than relying only on row order. Require a nonempty `fmax` map and a finite achieved frequency; retain the raw report and clock name. Never infer hardware success from numerical success.

8. **Assertions and environment.** The CLI refuses `python -O`, but assertions elsewhere also depend on optimisation being off. Clear or reject `PYTHONOPTIMIZE`, preserve the supplied C build flags, and record Python, dependencies, GCC, BLAS, CPU and operating system. `-march=native` means the native executables and timings are machine dependent. Keep BLAS thread counts at one as set by the script.

9. **Hashes versus scientific replication.** A SHA-256 manifest establishes integrity of the exact archived bytes. Timing columns, logs and plot metadata need not match across valid runs. A hash manifest generated from the same run is not an external ground truth. Assess numerical criteria separately from byte-level integrity and environment provenance.

10. **Extent of independence.** A separately written table validator, an immutable source snapshot, untouched upstream code and fresh execution provide independent orchestration and reporting. They do not replace the paper's mathematical proof or create an independent solver implementation. Source-run assertions in the interval, exact-arithmetic, geometry and RTL generators must remain enabled and their logs retained.

## Expected structural populations derived from generators

These are additional integrity contracts. They are stronger than the original aggregate checker and must be labelled as such.

| Table | Expected rows or groups | Unique row key / explanation |
| --- | --- | --- |
| `interval_box`, `reference_check` | 30 rows each | `(kind,bits,seed)`; each group covers 9,600 samples. |
| `boxes` | 156 rows when every intended subset is nonempty | `(kind,bits,tag,seed,method)`; 120 loop and 36 cloud comparisons. The generator explicitly omits empty constrained subsets. |
| `explanations` | 2,860 distinct decision groups; rival-row count varies | `(kind,index,rival)`; all rows in a decision describe one chosen step in `[2,4,8,12]`. |
| `rate` | 1,152 rows | `(group,kind,h,memory,step,method)`; 3,000 query cases behind each row. |
| `native`, `repeat` | 87,920 rows each | `(kind,N,index,fold,mode)`; `(2,860 + 3×512)×4×5`. |
| `blocks`, `blocks_repeat` | 98,304 rows each | `(N,seed,index,fold,mode)`; `3×2×1024×4×4`. |
| `matched` | 122,880 rows | `(N,seed,index,fold,mode)`; `3×2×1024×4×5`. |
| `block_check` | 6,144 rows | `(N,seed,index)`. |
| `long_check` | 1,536 rows | `(N,id)`; 512 per horizon. |
| `governor` | 7,424 rows, including 5,120 test rows | `(split,seed,id,tag,budget)`; test budget selected using design episodes. |
| `followup` | 8,192 rows | `(seed,id,tag,budget)`; 4 seeds × 512 episodes × 4 configurations. |
| `roadset` | 92,160 rows | `(bits,period,precision,step,episode)`; 4 configurations × 2 precisions × 120 steps × 96 episodes. |
| `tyres` | 1,920 rows | `(level,seed,tag,id)`; two seeds, 192 episodes; two regular and three low-friction configurations. |
| `rtl` | 687 rows when requested | `test` exactly 0–686; the first 516 have known references. |

## Interpretation of a passing run

A passing full numerical run supports reproduction of the pinned implementation's count, agreement and margin claims on its synthetic, seeded experiments. `src/check.py` prints timing medians but asserts no particular speedup, latency or tail-latency target. Benchmark evidence should therefore report the measured machine and timing distribution, with no machine-independent speedup guarantee.

The quantised first action is compared with the first action of the specified continuous quadratic programme. Success does not establish full-trajectory feasibility under all disturbances, real-vehicle or aircraft safety, certification of a physical product, or performance outside the stated models. These limits are also explicit in the [pinned README](https://github.com/kimphuctran/directional-mpc/blob/54c729d5955649dbc0014e24250f5b7a1696f9b4/README.md).

Report these categories separately in the delivery: source inspection; quick analytic test; full numerical execution; independent result validation; hardware execution; GitHub Actions execution. A workflow file that has been locally inspected and validated is ready to run, but it has not executed on GitHub until a real workflow run and artifact receipt exist.
