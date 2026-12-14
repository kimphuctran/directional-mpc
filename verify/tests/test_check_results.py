"""Synthetic regression tests for failure detection, not experimental evidence."""
from __future__ import annotations

import hashlib
import gzip
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd


MODULE_PATH = Path(__file__).resolve().parents[1] / "check_results.py"
spec = importlib.util.spec_from_file_location("independent_check_results", MODULE_PATH)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class IndependentResultCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def report(self, hardware="optional"):
        return checker.validate(self.root, hardware)

    def result(self, report, identifier):
        return next(c for c in report["checks"] if c["id"] == identifier)

    def write(self, name, frame):
        frame.to_csv(self.root / f"{name}.csv", index=False)

    def native_frame(self, n=1):
        return pd.DataFrame({"kind": ["road"] * n, "N": [16] * n,
                             "index": range(n), "fold": [0] * n, "mode": [0] * n,
                             "query": range(n), "ns": [10] * n, "step": [0] * n,
                             "stateactive": [0] * n, "code": [1] * n, "reference": [1] * n})

    def explanation_frame(self):
        return pd.DataFrame({"kind": ["road"], "index": [0], "episode": [0], "sample": [0],
                             "step": [2], "code": ["[0]"], "rival": ["[1]"], "reference": ["[0]"],
                             "separation": [2.0], "shift": [0.0], "half_radius": [1.0],
                             "guard": [0.0], "margin": [1.0], "minimum": [1.0], "accepted": [True]})

    def block_frame(self, horizons=(32,), sizes=(1,)):
        records = []
        for horizon, size in zip(horizons, sizes):
            for index in range(size):
                records.append({"N": horizon, "seed": 342751, "index": index, "fold": 0,
                                "mode": 2, "query": index, "ns": 10, "step": 1,
                                "stateactive": 1, "code": 1, "reference": 1, "raw": 1,
                                "normal": 0, "gap": 0, "plan_diff": 0.0002})
        return pd.DataFrame(records)

    def hardware_fixture(self):
        count = 687
        self.write("rtl", pd.DataFrame({
            "test": range(count), "query": list(range(516)) + [-1] * 171,
            "accepted": [1] * 275 + [0] * (count - 275), "candidate": [1] * count,
            "reference": [1] * 516 + [np.nan] * 171, "clocks": [290] * count,
        }))
        (self.root / "ecp5.json").write_text(json.dumps({"fmax": {"clk": {"achieved": 12.5}}}))

    def test_missing_results_fail_without_oracle_leakage(self):
        report = self.report()
        self.assertEqual(report["overall_status"], "fail")
        self.assertEqual(report["scope"]["hardware"], "not_run")
        criterion = self.result(report, "interval_box.reference_total")
        self.assertEqual(criterion["expected"], 288000)
        self.assertIsNone(criterion["observed"])
        self.assertEqual(criterion["status"], "fail")
        json.dumps(report, allow_nan=False)

    def test_empty_csv_does_not_pass_all_comparison(self):
        self.write("native", self.native_frame(0))
        report = self.report()
        self.assertEqual(self.result(report, "native.schema")["status"], "fail")
        self.assertIsNone(self.result(report, "native.agreement")["observed"])
        self.assertEqual(self.result(report, "native.agreement")["status"], "fail")

    def test_nonfinite_margin_fails_closed(self):
        frame = self.explanation_frame()
        frame.loc[0, "margin"] = np.inf
        self.write("explanations", frame)
        report = self.report()
        self.assertEqual(self.result(report, "explanations.schema")["status"], "fail")
        self.assertEqual(self.result(report, "explanations.margin_identity")["status"], "fail")
        json.dumps(report, allow_nan=False)

    def test_missing_required_margin_fails_closed(self):
        frame = self.explanation_frame()
        frame.loc[0, "margin"] = np.nan
        self.write("explanations", frame)
        report = self.report()
        self.assertEqual(self.result(report, "explanations.schema")["status"], "fail")

    def test_original_allclose_relative_tolerance_is_retained(self):
        frame = self.explanation_frame()
        frame.loc[0, "margin"] = 1.000009
        frame.loc[0, "minimum"] = 1.000009
        self.write("explanations", frame)
        report = self.report()
        observed = self.result(report, "explanations.margin_identity")
        self.assertEqual(observed["status"], "pass")
        self.assertGreater(observed["observed"]["max_absolute_difference"], 1e-10)
        self.assertEqual(observed["observed"]["rtol"], 1e-5)
        # A one-row fixture is deliberately insufficient for the scientific study.
        self.assertEqual(report["overall_status"], "fail")

    def test_invalid_fallback_code_cannot_hide_behind_agreement(self):
        frame = self.native_frame()
        frame.loc[0, ["code", "reference"]] = -999
        self.write("native", frame)
        report = self.report()
        self.assertEqual(self.result(report, "native.agreement")["status"], "pass")
        self.assertEqual(self.result(report, "native.invalid_codes")["status"], "fail")
        self.assertEqual(self.result(report, "native.coverage")["status"], "fail")

    def test_duplicated_rows_are_rejected(self):
        frame = self.native_frame()
        self.write("native", pd.concat([frame, frame], ignore_index=True))
        report = self.report()
        check = self.result(report, "native.coverage")
        self.assertEqual(check["status"], "fail")
        self.assertEqual(check["observed"]["duplicate_keys"], 1)

    def test_dual_csv_shadow_is_rejected(self):
        frame = self.native_frame()
        self.write("native", frame)
        frame.to_csv(self.root / "native.csv.gz", compression="gzip", index=False)
        report = self.report()
        self.assertEqual(self.result(report, "native.schema")["status"], "fail")
        self.assertIsNone(self.result(report, "native.agreement")["observed"])

    def test_duplicate_headers_rejected_before_pandas_renames_them(self):
        text = self.native_frame().to_csv(index=False).splitlines()
        payload = text[0] + ",code\n" + text[1] + ",1\n"
        for compressed in [False, True]:
            with self.subTest(compressed=compressed):
                target = self.root / ("native.csv.gz" if compressed else "native.csv")
                if compressed:
                    with gzip.open(target, "wt", encoding="utf-8") as handle:
                        handle.write(payload)
                else:
                    target.write_text(payload)
                report = self.report()
                result = self.result(report, "native.schema")
                self.assertEqual(result["status"], "fail")
                self.assertIn("duplicate CSV headers", result["detail"])
                self.assertIsNone(self.result(report, "native.agreement")["observed"])
                target.unlink()

    def test_negative_interval_counts_cannot_cancel_aggregate(self):
        frame = pd.DataFrame({"kind": ["road", "road"], "bits": [2, 3], "seed": [660151, 660151],
                              "references": [30000, 30000], "early": [-1, 26586]})
        self.write("interval_box", frame)
        report = self.report()
        self.assertEqual(self.result(report, "interval_box.early_total")["status"], "pass")
        check = self.result(report, "interval_box.count_domains")
        self.assertEqual(check["status"], "fail")
        self.assertEqual(check["observed"], 1)

    def test_reference_pass_count_cannot_exceed_population(self):
        self.write("reference_check", pd.DataFrame({"kind": ["road"], "bits": [2],
                    "seed": [660151], "n": [9600], "pass0": [288000]}))
        report = self.report()
        self.assertEqual(self.result(report, "reference_check.pass_total")["status"], "pass")
        self.assertEqual(self.result(report, "reference_check.count_domains")["status"], "fail")

    def test_rate_subset_counts_are_bounded_by_accepted_population(self):
        base = {"group": ["fresh"], "kind": ["road"], "h": [.25], "memory": [6], "step": [40],
                "method": ["full_cd"], "n": [3000], "passed": [2], "nonkkt": [1], "plan_far": [1], "errors": [0]}
        for column, value in [("passed", -1), ("passed", 3001), ("nonkkt", 3),
                              ("plan_far", -1), ("errors", 3)]:
            with self.subTest(column=column, value=value):
                frame = pd.DataFrame(base)
                frame.loc[0, column] = value
                self.write("rate", frame)
                report = self.report()
                self.assertEqual(self.result(report, "rate.count_domains")["status"], "fail")

    def test_wrong_horizon_labels_cannot_pass_by_sorted_values(self):
        self.write("blocks", self.block_frame((33, 64, 128), (1521, 1737, 1860)))
        report = self.report()
        check = self.result(report, "blocks.acceptances_by_horizon")
        self.assertEqual(check["observed"], {"33": 1521, "64": 1737, "128": 1860})
        self.assertEqual(check["status"], "fail")
        self.assertEqual(self.result(report, "blocks.coverage")["status"], "fail")

    def test_one_wrong_accepted_command_fails(self):
        frame = self.block_frame()
        frame.loc[0, "raw"] = 0
        self.write("blocks", frame)
        report = self.report()
        check = self.result(report, "blocks.wrong_accepted")
        self.assertEqual(check["observed"], 1)
        self.assertEqual(check["status"], "fail")

    def test_blank_lift_allowed_only_for_abstention(self):
        frame = self.block_frame()
        frame.loc[0, "step"] = 0
        self.write("blocks", frame)
        lift = pd.DataFrame({"N": [32], "seed": [342751], "index": [0], "reference": [.1], "lift": [np.nan]})
        self.write("block_check", lift)
        report = self.report()
        self.assertEqual(self.result(report, "block_check.schema")["status"], "pass")
        self.assertEqual(self.result(report, "block_check.abstention_alignment")["status"], "pass")
        lift.loc[0, "lift"] = .01
        self.write("block_check", lift)
        report = self.report()
        self.assertEqual(self.result(report, "block_check.abstention_alignment")["status"], "fail")

    def test_empty_freeze_dictionary_cannot_pass_vacuously(self):
        (self.root / "freeze.json").write_text("{}")
        report = self.report()
        self.assertEqual(self.result(report, "freeze.keys")["status"], "fail")
        self.assertEqual(self.result(report, "freeze.road.sha256")["status"], "fail")

    def test_model_hash_mutation_is_detected(self):
        frozen = {}
        for kind in checker.KINDS:
            payload = (kind + " fixture").encode()
            (self.root / f"{kind}_fit.npz").write_bytes(payload)
            frozen[kind] = hashlib.sha256(payload).hexdigest()
        (self.root / "freeze.json").write_text(json.dumps(frozen))
        report = self.report()
        self.assertEqual(self.result(report, "freeze.road.sha256")["status"], "pass")
        (self.root / "road_fit.npz").write_bytes(b"changed")
        report = self.report()
        self.assertEqual(self.result(report, "freeze.road.sha256")["status"], "fail")

    def test_partial_optional_hardware_is_failure(self):
        (self.root / "ecp5.json").write_text(json.dumps({"fmax": {"clk": {"achieved": 20}}}))
        report = self.report("optional")
        self.assertEqual(report["scope"]["hardware"], "fail")
        self.assertEqual(self.result(report, "hardware.required_reports")["status"], "fail")

    def test_required_hardware_cannot_be_silently_skipped(self):
        report = self.report("required")
        self.assertEqual(report["scope"]["hardware"], "fail")

    def test_valid_synthetic_hardware_is_separate_from_numerical_status(self):
        self.hardware_fixture()
        report = self.report("required")
        self.assertEqual(report["scope"]["hardware"], "pass")
        self.assertEqual(report["scope"]["numerical"], "fail")
        self.assertEqual(report["overall_status"], "fail")

    def test_missing_hardware_reference_is_not_a_free_pass(self):
        self.hardware_fixture()
        frame = pd.read_csv(self.root / "rtl.csv")
        frame.loc[0, "reference"] = np.nan
        self.write("rtl", frame)
        report = self.report("required")
        self.assertEqual(self.result(report, "rtl.reference_coverage")["status"], "fail")
        self.assertEqual(report["scope"]["hardware"], "fail")

    def test_excluded_hardware_rejects_stale_reports(self):
        self.hardware_fixture()
        report = self.report("excluded")
        self.assertEqual(report["scope"]["hardware"], "fail")
        self.assertEqual(self.result(report, "hardware.excluded_reports_absent")["status"], "fail")


if __name__ == "__main__":
    unittest.main()
