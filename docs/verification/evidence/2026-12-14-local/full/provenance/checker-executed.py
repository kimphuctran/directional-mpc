#!/usr/bin/env python3
"""Independently inspect Directional-MPC result files without importing its code.

The scientific criteria reproduce src/check.py at commit
54c729d5955649dbc0014e24250f5b7a1696f9b4. Additional integrity criteria reject
missing, empty, non-finite, duplicated or incomplete datasets. An expected count
is never substituted for an observation. This checks stored results; it is not
an independent reimplementation of the control algorithm or interval proofs.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable

import numpy as np
import pandas as pd


SOURCE_COMMIT = "54c729d5955649dbc0014e24250f5b7a1696f9b4"
KINDS = ["air", "pair", "road"]
HORIZONS = [32, 64, 128]
BLOCK_SEEDS = [342751, 680123]
LOOP_SEEDS = [660151, 882097]
BITS = [2, 3, 4, 5, 8]
RATE_METHODS = sorted([
    "original", "gap", "radial_cd", "iso_drop", "iso_cd", "jac_cd",
    "full_shared", "full_drop", "full_cd", "matched_gap", "optim_gap", "optim_dir",
])


class DataUnavailable(ValueError):
    """The available bytes cannot support a numerical observation."""


def json_safe(value: Any) -> Any:
    """Use explicit strings for non-finite diagnostics; emit strict JSON."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list, set)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    return value


def schema(columns: str, *, rows: int | None = None, key: str = "",
           numeric: str = "", integer: str = "", binary: str = "",
           nullable: str = "", labels: dict | None = None,
           ranges: dict | None = None) -> dict:
    return {"columns": columns.split(), "rows": rows, "key": key.split(),
            "numeric": numeric.split(), "integer": integer.split(),
            "binary": binary.split(), "nullable": nullable.split(),
            "labels": labels or {}, "ranges": ranges or {}}


SCHEMAS = {
    "interval_box": schema(
        "kind bits seed references early", rows=30, key="kind bits seed",
        numeric="bits seed references early", integer="bits seed references early",
        labels={"kind": KINDS, "bits": BITS, "seed": LOOP_SEEDS}),
    "reference_check": schema(
        "kind bits seed n pass0", rows=30, key="kind bits seed",
        numeric="bits seed n pass0", integer="bits seed n pass0",
        labels={"kind": KINDS, "bits": BITS, "seed": LOOP_SEEDS}),
    "boxes": schema(
        "kind bits tag seed method all constrained passed", rows=156,
        key="kind bits tag seed method", numeric="bits seed all constrained passed",
        integer="bits seed all constrained passed",
        labels={"kind": KINDS, "bits": BITS,
                "tag": ["cloud1.15", "cloud1.5", "cloud2.0", "loop"],
                "seed": sorted(LOOP_SEEDS + [763381]),
                "method": ["clip", "hinge", "real", "ridge"]}),
    "explanations": schema(
        "kind index episode sample step code rival reference separation shift "
        "half_radius guard margin minimum accepted", key="kind index rival",
        numeric="index episode sample step separation shift half_radius guard margin minimum accepted",
        integer="index episode sample step", binary="accepted",
        labels={"kind": KINDS}, ranges={"index": [0, 9599], "sample": [0, 119],
                                     "episode": [0, 79]}),
    "rate": schema(
        "group kind h memory step method n passed nonkkt plan_far errors", rows=1152,
        key="group kind h memory step method",
        numeric="h memory step n passed nonkkt plan_far errors",
        integer="memory step n passed nonkkt plan_far errors",
        labels={"group": ["fresh", "legacy"], "kind": ["air", "road"],
                "memory": [0, 6], "step": [10, 20, 40], "method": RATE_METHODS}),
    "long_check": schema(
        "N id code rad margin verified", rows=1536, key="N id",
        numeric="N id code rad margin verified", integer="N id code", binary="verified",
        labels={"N": HORIZONS}, ranges={"id": [0, 511]}),
    "block_check": schema(
        "N seed index reference lift", rows=6144, key="N seed index",
        numeric="N seed index reference lift", integer="N seed index", nullable="lift",
        labels={"N": HORIZONS, "seed": BLOCK_SEEDS}, ranges={"index": [0, 1023]}),
    "governor": schema(
        "split seed id tag budget exc", rows=7424, key="split seed id tag budget",
        numeric="seed id budget exc", integer="seed id", binary="exc",
        labels={"split": ["design", "test"], "tag": ["both", "gov", "mixed", "original", "yaw"]},
        ranges={"id": [0, 511]}),
    "followup": schema(
        "seed id tag budget exc", rows=8192, key="seed id tag budget",
        numeric="seed id budget exc", integer="seed id", binary="exc",
        labels={"seed": [130253, 744259, 895571, 901627], "tag": ["gov", "original"],
                "budget": [1.6, 1.8, 2.0]}, ranges={"id": [0, 511]}),
    "roadset": schema(
        "bits period precision step episode error proxy", rows=92160,
        key="bits period precision step episode",
        numeric="bits period precision step episode error proxy",
        integer="bits period precision step episode",
        labels={"bits": [4, 5, 8], "period": [0, 11], "precision": [20, 24]},
        ranges={"step": [0, 119], "episode": [0, 95]}),
    "tyres": schema(
        "level seed tag id depart", rows=1920, key="level seed tag id",
        numeric="seed id depart", integer="seed id", binary="depart",
        labels={"level": ["low", "regular"], "seed": [315781, 915301],
                "tag": ["circle", "ideal", "reduced"]}, ranges={"id": [0, 191]}),
    "rtl": schema(
        "test query accepted candidate reference clocks", rows=687, key="test",
        numeric="test query accepted candidate reference clocks",
        integer="test query candidate reference clocks", binary="accepted", nullable="reference",
        ranges={"test": [0, 686]}),
}
for _tag in ("blocks", "blocks_repeat"):
    SCHEMAS[_tag] = schema(
        "N seed index fold mode query ns step stateactive code reference raw normal gap plan_diff",
        rows=98304, key="N seed index fold mode",
        numeric="N seed index fold mode query ns step stateactive code reference raw normal gap plan_diff",
        integer="N seed index fold mode query ns step stateactive code reference raw",
        binary="step normal gap",
        labels={"N": HORIZONS, "seed": BLOCK_SEEDS, "fold": [0, 1, 2, 3], "mode": [0, 1, 2, 3]},
        ranges={"index": [0, 1023], "query": [0, 9215], "ns": [0, None]})
for _tag in ("native", "repeat", "matched"):
    _matched = _tag == "matched"
    SCHEMAS[_tag] = schema(
        ("N seed" if _matched else "kind N") + " index fold mode query ns step stateactive code reference",
        rows=122880 if _matched else 87920,
        key=("N seed" if _matched else "kind N") + " index fold mode",
        numeric=("seed " if _matched else "") + "N index fold mode query ns step stateactive code reference",
        integer=("seed " if _matched else "") + "N index fold mode query ns step stateactive code reference",
        labels={"N": HORIZONS if _matched else [16, 32, 64, 128],
                "fold": [0, 1, 2, 3], "mode": [0, 1, 2, 3, 4],
                **({"seed": BLOCK_SEEDS} if _matched else {"kind": KINDS})},
        ranges={"ns": [0, None], "index": [0, 1023 if _matched else 9599], "query": [0, 9599]})


class Inspector:
    def __init__(self, results: Path, hardware: str = "optional"):
        self.root = Path(results)
        self.hardware = hardware
        self.checks: list[dict] = []
        self.cache: dict[str, pd.DataFrame | Exception] = {}
        self.json_cache: dict[str, Any] = {}
        self.hardware_status = "not_run"
        self.timings: dict = {}

    def record(self, identifier: str, expected: Any, observed: Any,
               passed: bool, detail: str = "", scope: str = "numerical",
               origin: str = "upstream") -> None:
        self.checks.append({"id": identifier, "status": "pass" if passed else "fail",
                            "scope": scope, "origin": origin,
                            "expected": json_safe(expected), "observed": json_safe(observed),
                            "detail": detail})

    def check(self, identifier: str, expected: Any, compute: Callable[[], Any],
              predicate: Callable[[Any], bool] | None = None, *, detail: str = "",
              scope: str = "numerical", origin: str = "upstream") -> None:
        try:
            observed = compute()
            passed = bool(predicate(observed)) if predicate else json_safe(observed) == json_safe(expected)
        except Exception as exc:
            self.record(identifier, expected, None, False,
                        f"Observation unavailable: {type(exc).__name__}: {exc}", scope, origin)
        else:
            self.record(identifier, expected, observed, passed, detail, scope, origin)

    def read_json(self, name: str) -> Any:
        if name not in self.json_cache:
            def reject_constant(token: str) -> None:
                raise DataUnavailable(f"Non-finite JSON token {token} in {name}")
            try:
                self.json_cache[name] = json.loads((self.root / name).read_text(), parse_constant=reject_constant)
            except Exception as exc:
                self.json_cache[name] = exc
        value = self.json_cache[name]
        if isinstance(value, Exception):
            raise DataUnavailable(str(value)) from value
        return value

    def table(self, name: str) -> pd.DataFrame:
        if name in self.cache:
            value = self.cache[name]
            if isinstance(value, Exception):
                raise DataUnavailable(str(value)) from value
            return value
        spec = SCHEMAS[name]
        scope = "hardware" if name == "rtl" else "numerical"
        expected_schema = {"nonempty": True, "required_columns": spec["columns"],
                           "finite_numeric": spec["numeric"], "nullable": spec["nullable"]}
        try:
            paths = [p for p in (self.root / f"{name}.csv", self.root / f"{name}.csv.gz") if p.is_file()]
            if len(paths) != 1:
                raise DataUnavailable(f"Expected exactly one of {name}.csv or {name}.csv.gz; found {len(paths)}")
            opener = gzip.open if paths[0].suffix == ".gz" else open
            with opener(paths[0], "rt", encoding="utf-8-sig", newline="") as handle:
                header = next(csv.reader(handle), None)
            if not header:
                raise DataUnavailable(f"{paths[0].name} has no CSV header")
            duplicates = sorted({col for col in header if header.count(col) > 1})
            if duplicates:
                raise DataUnavailable(f"{paths[0].name}: duplicate CSV headers {duplicates}")
            data = pd.read_csv(paths[0])
            if data.empty:
                raise DataUnavailable(f"{paths[0].name} has no data rows")
            missing = sorted(set(spec["columns"]) - set(data.columns))
            if missing:
                raise DataUnavailable(f"{paths[0].name} lacks columns {missing}")
            for col in spec["columns"]:
                if col not in spec["nullable"] and data[col].isna().any():
                    raise DataUnavailable(f"{paths[0].name}: missing value in required column {col}")
            for col in spec["numeric"]:
                data[col] = pd.to_numeric(data[col], errors="raise")
                values = data[col].dropna() if col in spec["nullable"] else data[col]
                if not np.isfinite(values.to_numpy(dtype=float)).all():
                    raise DataUnavailable(f"{paths[0].name}: non-finite value in {col}")
                if col in spec["integer"] and not (values == np.floor(values)).all():
                    raise DataUnavailable(f"{paths[0].name}: non-integer value in {col}")
                if col in spec["binary"] and not values.isin([0, 1]).all():
                    raise DataUnavailable(f"{paths[0].name}: non-binary value in {col}")
        except Exception as exc:
            self.cache[name] = exc
            self.record(f"{name}.schema", expected_schema, None, False, str(exc), scope, "additional_integrity")
            raise DataUnavailable(str(exc)) from exc

        self.cache[name] = data
        self.record(f"{name}.schema", expected_schema,
                    {"file": paths[0].name, "rows": len(data), "required_columns_present": True,
                     "required_values_valid": True}, True,
                    "Only block lift margins and hardware references may contain intentional blanks.",
                    scope, "additional_integrity")
        coverage_expected = {"duplicate_keys": 0, "labels": spec["labels"],
                             "range_violations": {k: 0 for k in spec["ranges"]}}
        coverage_observed = {
            "duplicate_keys": int(data.duplicated(spec["key"]).sum()) if spec["key"] else 0,
            "labels": {col: sorted(data[col].unique().tolist()) for col in spec["labels"]},
            "range_violations": {}}
        if spec["rows"] is not None:
            coverage_expected["rows"] = spec["rows"]
            coverage_observed["rows"] = len(data)
        for col, (lower, upper) in spec["ranges"].items():
            invalid = (data[col] < lower) if lower is not None else pd.Series(False, index=data.index)
            if upper is not None:
                invalid |= data[col] > upper
            coverage_observed["range_violations"][col] = int(invalid.sum())
        self.record(f"{name}.coverage", coverage_expected, coverage_observed,
                    json_safe(coverage_expected) == json_safe(coverage_observed),
                    "Row counts, labels and unique keys are derived from the frozen source generators.",
                    scope, "additional_integrity")
        return data

    def subset(self, name: str, **filters: Any) -> pd.DataFrame:
        data = self.table(name)
        for key, value in filters.items():
            data = data.loc[data[key] == value]
        if data.empty:
            raise DataUnavailable(f"Empty required subset of {name}: {filters}")
        return data

    def totals(self, name: str, groups: str | list[str], column: str,
               filters: dict | None = None) -> dict:
        data = self.subset(name, **(filters or {}))
        return data.groupby(groups, sort=True, dropna=False)[column].sum().to_dict()

    def run(self) -> dict:
        self.frozen_models()
        self.box_results()
        self.slew_results()
        self.native_results()
        self.block_results()
        self.application_results()
        self.hardware_results()
        numerical = [c for c in self.checks if c["scope"] == "numerical"]
        numerical_passed = bool(numerical) and all(c["status"] == "pass" for c in numerical)
        passed = numerical_passed and self.hardware_status != "fail"
        return {
            "schema_version": 1,
            "source_commit": SOURCE_COMMIT,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "overall_status": "pass" if passed else "fail",
            "scope": {"numerical": "pass" if numerical_passed else "fail",
                      "hardware": self.hardware_status},
            "interpretation": (
                "Observed values were read from result files. This report does not establish that the files "
                "were generated during this run; use run.json, logs and SHA256SUMS for execution provenance. "
                "Expected values are assertions from the pinned source or generator-derived integrity rules. "
                "Frozen-model hashes test internal consistency, not equality with independently published model hashes."
            ),
            "checks": self.checks,
            "timing_observations": self.timings,
            "counts": {"pass": sum(c["status"] == "pass" for c in self.checks),
                       "fail": sum(c["status"] == "fail" for c in self.checks)},
        }

    def frozen_models(self) -> None:
        self.check("freeze.keys", KINDS, lambda: sorted(self.read_json("freeze.json")),
                   origin="additional_integrity")
        for kind in KINDS:
            def compare(k: str = kind) -> dict:
                frozen = self.read_json("freeze.json")
                if not isinstance(frozen, dict) or k not in frozen:
                    raise DataUnavailable(f"No declared digest for {k}_fit.npz")
                expected = frozen[k]
                if not isinstance(expected, str) or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
                    raise DataUnavailable(f"Invalid SHA-256 digest for {k}_fit.npz")
                observed = hashlib.sha256((self.root / f"{k}_fit.npz").read_bytes()).hexdigest()
                return {"declared_sha256": expected, "observed_sha256": observed, "matches": expected == observed}
            self.check(f"freeze.{kind}.sha256", {"matches_freeze_json": True}, compare,
                       lambda o: o["matches"],
                       detail="Self-consistency of generated model bytes and freeze.json; no published hash oracle is claimed.")

    def box_results(self) -> None:
        self.check("interval_box.reference_total", 288000,
                   lambda: int(self.table("interval_box").references.sum()))
        self.check("interval_box.early_total", 26585,
                   lambda: int(self.table("interval_box").early.sum()))
        self.check("interval_box.references_per_case", [9600],
                   lambda: sorted(self.table("interval_box").references.unique().tolist()), origin="additional_integrity")
        self.check("interval_box.count_domains", 0,
                   lambda: self.invalid_counts("interval_box", "references", {"early": "references"}),
                   detail="Every row must satisfy 0 <= early <= references, with references >= 0.",
                   origin="additional_integrity")
        self.check("boxes.early_agreement", {"difference": 0},
                   lambda: {"difference": int(self.subset("boxes", method="hinge", tag="loop").passed.sum()
                                             - self.table("interval_box").early.sum())})
        self.check("boxes.low_bit_acceptances", {"air": 14541, "pair": 3689, "road": 3597},
                   lambda: self.subset("boxes", method="hinge", tag="loop").query("bits < 8").groupby("kind").passed.sum().to_dict())
        self.check("boxes.generator_grid", {"loop": 120, "cloud": 36, "invalid_rows": 0}, self.box_grid,
                   origin="additional_integrity")
        self.check("reference_check.pass_total", 288000,
                   lambda: int(self.table("reference_check").pass0.sum()))
        self.check("reference_check.samples_per_case", [9600],
                   lambda: sorted(self.table("reference_check").n.unique().tolist()), origin="additional_integrity")
        self.check("reference_check.count_domains", 0,
                   lambda: self.invalid_counts("reference_check", "n", {"pass0": "n"}),
                   detail="Every row must satisfy 0 <= pass0 <= n, with n >= 0.",
                   origin="additional_integrity")
        self.check("explanations.decision_count", 2860,
                   lambda: self.table("explanations").groupby(["kind", "index"]).ngroups)
        self.check("explanations.margin_identity", {"allclose": True, "rtol": 1e-5, "atol": 1e-10},
                   lambda: self.margin_check(False), lambda o: o["allclose"],
                   detail="Original np.allclose semantics: atol=1e-10 PLUS default rtol=1e-5, equal_nan=False.")
        self.check("explanations.minimum_identity", {"allclose": True, "rtol": 1e-5, "atol": 1e-10},
                   lambda: self.margin_check(True), lambda o: o["allclose"],
                   detail="Group minima use (kind,index); relative tolerance is retained exactly.")
        self.check("explanations.index_metadata", {"invalid_index_metadata": 0, "invalid_steps": 0,
                                                  "multiple_steps_per_decision": 0},
                   self.explanation_metadata, origin="additional_integrity")

    def box_grid(self) -> dict:
        d = self.table("boxes")
        loop = d.tag == "loop"
        valid = ((loop & d.seed.isin(LOOP_SEEDS) & d.bits.isin(BITS) & (d["all"] == 9600)) |
                 (~loop & d.tag.isin(["cloud1.15", "cloud1.5", "cloud2.0"]) &
                  (d.seed == 763381) & (d.bits == 4) & (d["all"] == 4000)))
        valid &= (d.passed >= 0) & (d.passed <= d.constrained) & (d.constrained <= d["all"])
        return {"loop": int(loop.sum()), "cloud": int((~loop).sum()), "invalid_rows": int((~valid).sum())}

    def invalid_counts(self, name: str, population: str, upper_bounds: dict[str, str]) -> int:
        """Count invalid rows so negative entries cannot cancel positive totals."""
        data = self.table(name)
        invalid = data[population] < 0
        for column, upper in upper_bounds.items():
            invalid |= (data[column] < 0) | (data[column] > data[upper])
        return int(invalid.sum())

    def margin_check(self, minimum: bool) -> dict:
        d = self.table("explanations")
        left = d.groupby(["kind", "index"]).margin.transform("min") if minimum else (
            d.separation + d["shift"] - d.half_radius - d.guard)
        right = d.minimum if minimum else d.margin
        good = np.isclose(left, right, rtol=1e-5, atol=1e-10, equal_nan=False)
        return {"allclose": bool(good.all()), "rtol": 1e-5, "atol": 1e-10,
                "rows": len(d), "outside_tolerance": int((~good).sum()),
                "max_absolute_difference": float(np.max(np.abs(left - right)))}

    def explanation_metadata(self) -> dict:
        d = self.table("explanations")
        return {"invalid_index_metadata": int(((d.episode != d["index"] // 120) | (d["sample"] != d["index"] % 120)).sum()),
                "invalid_steps": int((~d.step.isin([2, 4, 8, 12])).sum()),
                "multiple_steps_per_decision": int((d.groupby(["kind", "index"]).step.nunique() != 1).sum())}

    def slew_results(self) -> None:
        filters = {"group": "fresh", "memory": 6, "step": 40}
        self.check("rate.selected_errors", 0, lambda: int((self.subset("rate", **filters).errors != 0).sum()))
        expected = {"full_shared": 8980, "full_drop": 20372, "full_cd": 20574, "optim_gap": 7852}
        self.check("rate.selected_acceptances", expected,
                   lambda: {k: self.totals("rate", "method", "passed", filters)[k] for k in expected})
        self.check("rate.full_cd_nonkkt", 20141,
                   lambda: int(self.totals("rate", "method", "nonkkt", filters)["full_cd"]))
        self.check("rate.full_cd_plan_far", 16270,
                   lambda: int(self.totals("rate", "method", "plan_far", filters)["full_cd"]))
        self.check("rate.count_domains", 0,
                   lambda: self.invalid_counts("rate", "n", {
                       "passed": "n", "nonkkt": "passed", "plan_far": "passed", "errors": "passed"}),
                   detail="0 <= passed <= n. nonkkt, plan_far and errors count subsets of accepted cases in slew.score(), so each is between 0 and passed.",
                   origin="additional_integrity")
        self.check("rate.generator_grid", {"samples_per_row": [3000], "h_values": sorted([round(x, 12) for x in [.25, .5, 32/127, 64/127]]),
                                           "rows_in_selected_slice": 96},
                   lambda: {"samples_per_row": sorted(self.table("rate").n.unique().tolist()),
                            "h_values": sorted(self.table("rate").h.round(12).unique().tolist()),
                            "rows_in_selected_slice": len(self.subset("rate", **filters))},
                   detail="h labels are rounded to 12 decimal places only for CSV coverage comparison; no scientific tolerance is changed.",
                   origin="additional_integrity")
        self.check("exact_tie.reference", 64, lambda: self.read_json("exact_tie.json")["ref"])

    def native_results(self) -> None:
        for tag in ["native", "repeat", "matched"]:
            self.check(f"{tag}.agreement", 0,
                       lambda t=tag: int((self.table(t).code != self.table(t).reference).sum()))
            self.check(f"{tag}.invalid_codes", 0,
                       lambda t=tag: int((self.table(t).code == -999).sum()))
            if tag != "matched":
                self.check(f"{tag}.query_coverage", {"datasets": [["air", 16], ["air", 32], ["air", 64], ["air", 128], ["pair", 16], ["road", 16]],
                                                     "invalid_repetition_groups": 0, "holdout_queries": 2860,
                                                     "long_queries": {32: 512, 64: 512, 128: 512}},
                           lambda t=tag: self.native_coverage(t), origin="additional_integrity")
        self.check("long_check.verified_total", 1536,
                   lambda: int(self.table("long_check").verified.sum()))

    def native_coverage(self, tag: str) -> dict:
        d = self.table(tag)
        u = self.subset(tag, mode=0, fold=0)
        return {"datasets": d[["kind", "N"]].drop_duplicates().sort_values(["kind", "N"]).values.tolist(),
                "invalid_repetition_groups": int((d.groupby(["kind", "N", "index"]).size() != 20).sum()),
                "holdout_queries": int((u.N == 16).sum()),
                "long_queries": u[u.N > 16].groupby("N").size().to_dict()}

    def block_results(self) -> None:
        for tag in ["blocks", "blocks_repeat"]:
            def primary(t: str = tag) -> pd.DataFrame:
                return self.subset(t, mode=2, fold=0)
            self.check(f"{tag}.primary_count", 6144, lambda f=primary: len(f()))
            self.check(f"{tag}.unchecked_mismatches", 5,
                       lambda f=primary: int((f().raw != f().reference).sum()))
            self.check(f"{tag}.wrong_accepted", 0,
                       lambda f=primary: int(((f().raw != f().reference) & (f().step > 0)).sum()))
            self.check(f"{tag}.checked_agreement", 0,
                       lambda t=tag: int((self.table(t).query("mode != 1").code != self.table(t).query("mode != 1").reference).sum()))
            self.check(f"{tag}.acceptances_by_horizon", {32: 1521, 64: 1737, 128: 1860},
                       lambda f=primary: f().groupby("N").step.sum().to_dict())
            self.check(f"{tag}.active_acceptances_by_horizon", {32: 1000, 64: 1171, 128: 1281},
                       lambda f=primary: f().query("stateactive > 0").groupby("N").step.sum().to_dict())
            self.check(f"{tag}.normal_acceptances_by_horizon", {32: 237, 64: 983, 128: 1220},
                       lambda f=primary: f().groupby("N").normal.sum().to_dict())
            self.check(f"{tag}.gap_acceptances_by_horizon", {32: 54, 64: 815, 128: 1128},
                       lambda f=primary: f().groupby("N").gap.sum().to_dict())
            self.check(f"{tag}.different_accepted_plans", 5110,
                       lambda f=primary: int(((f().step > 0) & (f().plan_diff > 1e-4)).sum()))
            try:
                table = self.table(tag)
                self.timings[tag] = {"status": "observed", "unit": "microseconds",
                    "aggregation": "median ns / 1000 by N and mode, using all four folds; no pass threshold",
                    "medians": [{"N": int(n), "mode": int(m), "median_us": float(v / 1000)}
                                for (n, m), v in table.groupby(["N", "mode"]).ns.median().items()]}
            except DataUnavailable as exc:
                self.timings[tag] = {"status": "not_observed", "reason": str(exc)}
        self.check("block_check.positive_references", 6144,
                   lambda: int((self.table("block_check").reference > 0).sum()))
        self.check("block_check.positive_lifts", 5118,
                   lambda: int((self.table("block_check").lift > 0).sum()))
        self.check("block_check.abstention_alignment", 0, self.lift_alignment,
                   detail="Blank lift margins must correspond exactly to unaccepted mode-2, fold-0 queries.",
                   origin="additional_integrity")
        self.check("matched.active_acceptances_by_horizon", {32: 35, 64: 32, 128: 30},
                   lambda: self.subset("matched", mode=2, fold=0).query("stateactive > 0").assign(
                       accepted=lambda d: d.step > 0).groupby("N").accepted.sum().to_dict())
        self.check("matched.query_alignment", 0, self.matched_alignment, origin="additional_integrity")

    def lift_alignment(self) -> int:
        left = self.subset("blocks", mode=2, fold=0)[["N", "seed", "index", "step"]]
        right = self.table("block_check")
        d = left.merge(right, on=["N", "seed", "index"], how="outer", validate="one_to_one", indicator=True)
        invalid = ((d["_merge"] != "both") | ((d.step > 0) != d.lift.notna()) |
                   (d.lift.notna() & (d.lift <= 0)))
        return int(invalid.sum())

    def matched_alignment(self) -> int:
        columns = ["N", "seed", "index", "query", "reference"]
        a = self.subset("blocks", mode=0, fold=0)[columns]
        b = self.subset("matched", mode=0, fold=0)[columns]
        d = a.merge(b, on=["N", "seed", "index"], suffixes=("_blocks", "_matched"),
                    how="outer", validate="one_to_one", indicator=True)
        return int(((d["_merge"] != "both") | (d.query_blocks != d.query_matched) |
                    (d.reference_blocks != d.reference_matched)).sum())

    def application_results(self) -> None:
        self.check("governor.test_excursions", {"original": 52, "mixed": 52, "yaw": 70, "gov": 1, "both": 1},
                   lambda: self.totals("governor", "tag", "exc", {"split": "test"}))
        self.check("governor.test_coverage", {"rows": 5120, "seeds": [911301, 951113],
                                              "episodes_per_seed_tag": [512], "budget_count": 1},
                   self.governor_coverage, origin="additional_integrity")
        self.check("followup.excursions", {"gov|1.6": 0, "gov|1.8": 0, "gov|2": 1, "original|2": 105},
                   lambda: {f"{tag}|{budget:g}": value for (tag, budget), value in
                            self.totals("followup", ["tag", "budget"], "exc").items()},
                   detail="Explicit labels preserve the original sorted group order and reject relabelled groups.")
        self.check("followup.group_coverage", {"gov|1.6": 2048, "gov|1.8": 2048, "gov|2": 2048, "original|2": 2048},
                   lambda: {f"{tag}|{budget:g}": count for (tag, budget), count in
                            self.table("followup").groupby(["tag", "budget"]).size().items()},
                   origin="additional_integrity")
        self.check("roadset.max_abs_error", {"strictly_less_than": .125},
                   lambda: float(self.table("roadset").error.abs().max()), lambda x: x < .125)
        self.check("roadset.max_abs_proxy", {"strictly_less_than": 1.403},
                   lambda: float(self.table("roadset").proxy.abs().max()), lambda x: x < 1.403)
        self.check("roadset.configurations", [[4, 0], [4, 11], [5, 0], [8, 0]],
                   lambda: self.table("roadset")[["bits", "period"]].drop_duplicates().sort_values(["bits", "period"]).values.tolist(),
                   origin="additional_integrity")
        self.check("tyres.low_circle_departures", 3,
                   lambda: int(self.subset("tyres", level="low", tag="circle").depart.sum()))
        self.check("tyres.group_coverage", {"low|circle": 384, "low|ideal": 384, "low|reduced": 384,
                                             "regular|circle": 384, "regular|ideal": 384},
                   lambda: {f"{level}|{tag}": count for (level, tag), count in
                            self.table("tyres").groupby(["level", "tag"]).size().items()},
                   origin="additional_integrity")

    def governor_coverage(self) -> dict:
        d = self.subset("governor", split="test")
        return {"rows": len(d), "seeds": sorted(d.seed.unique().tolist()),
                "episodes_per_seed_tag": sorted(d.groupby(["seed", "tag"]).size().unique().tolist()),
                "budget_count": d.budget.nunique()}

    def hardware_results(self) -> None:
        exists = {"rtl": any((self.root / name).is_file() for name in ["rtl.csv", "rtl.csv.gz"]),
                  "ecp5": (self.root / "ecp5.json").is_file()}
        if self.hardware == "excluded":
            ok = not any(exists.values())
            self.record("hardware.excluded_reports_absent", {"rtl": False, "ecp5": False}, exists,
                        ok, "Excluded hardware must not inherit stale reports.", "hardware", "additional_integrity")
            self.hardware_status = "not_run" if ok else "fail"
            return
        if not any(exists.values()) and self.hardware == "optional":
            self.hardware_status = "not_run"
            return
        self.record("hardware.required_reports", {"rtl": True, "ecp5": True}, exists,
                    all(exists.values()), "Both reports are needed; a partial hardware run cannot pass.",
                    "hardware", "additional_integrity")
        if not all(exists.values()):
            self.hardware_status = "fail"
            return
        self.check("rtl.case_count", 687, lambda: len(self.table("rtl")), scope="hardware")
        self.check("rtl.nominal_acceptances", 275,
                   lambda: int(self.table("rtl").iloc[:516].accepted.sum()), scope="hardware")
        self.check("rtl.cycles", [290], lambda: sorted(self.table("rtl").clocks.unique().tolist()), scope="hardware")
        self.check("rtl.wrong_accepted", 0,
                   lambda: int((self.table("rtl").reference.notna() &
                                (self.table("rtl").candidate != self.table("rtl").reference) &
                                (self.table("rtl").accepted == 1)).sum()), scope="hardware")
        self.check("rtl.reference_coverage", {"known_first_516": 516, "known_after_516": 0, "test_order_correct": True},
                   lambda: {"known_first_516": int(self.table("rtl").iloc[:516].reference.notna().sum()),
                            "known_after_516": int(self.table("rtl").iloc[516:].reference.notna().sum()),
                            "test_order_correct": self.table("rtl").test.tolist() == list(range(687))},
                   scope="hardware", origin="additional_integrity")
        self.check("ecp5.first_clock_fmax", {"strictly_greater_than_MHz": 10}, self.first_fmax,
                   lambda x: x["achieved_MHz"] > 10, scope="hardware")
        self.hardware_status = "pass" if all(c["status"] == "pass" for c in self.checks if c["scope"] == "hardware") else "fail"

    def first_fmax(self) -> dict:
        clocks = self.read_json("ecp5.json")["fmax"]
        if not isinstance(clocks, dict) or not clocks:
            raise DataUnavailable("ecp5.json fmax must be a nonempty object")
        name, clock = next(iter(clocks.items()))
        value = float(clock["achieved"])
        if not math.isfinite(value):
            raise DataUnavailable("ecp5.json first-clock achieved frequency is non-finite")
        return {"clock": name, "achieved_MHz": value, "clock_count": len(clocks)}


def validate(results: Path, hardware: str = "optional") -> dict:
    if hardware not in {"required", "optional", "excluded"}:
        raise ValueError(f"Unsupported hardware mode: {hardware}")
    return Inspector(results, hardware).run()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hardware", choices=["required", "optional", "excluded"], default="optional")
    args = parser.parse_args(argv)
    report = validate(args.results, args.hardware)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + ".tmp")
    temporary.write_text(json.dumps(json_safe(report), indent=2, allow_nan=False) + "\n")
    temporary.replace(args.output)
    print(f"Independent result checks: {report['overall_status']}; "
          f"{report['counts']['pass']} passed, {report['counts']['fail']} failed; "
          f"hardware={report['scope']['hardware']}")
    for check in report["checks"]:
        if check["status"] == "fail":
            print(f"FAIL {check['id']}: {check['detail'] or json.dumps(check['observed'])}")
    return 0 if report["overall_status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
