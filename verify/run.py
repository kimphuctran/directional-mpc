#!/usr/bin/env python3
"""Run the immutable Directional-MPC source in a fresh, isolated directory."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tarfile
import time

from integrity import sha256, write_manifest

HERE = Path(__file__).resolve().parent
THREAD_ENV = {
    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "BLIS_NUM_THREADS": "1",
    "PYTHONHASHSEED": "0", "PYTHONOPTIMIZE": "0", "PYTHONUNBUFFERED": "1",
    "MPLBACKEND": "Agg", "TZ": "UTC",
}
STAGES = ("source", "environment", "smoke", "study", "audit", "figures", "hardware",
          "original_check", "hardware_check", "independent_check", "source_unchanged")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, data: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def checked_output(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.check_output(args, cwd=cwd, text=True, stderr=subprocess.STDOUT, timeout=30).strip()


def terminate_process_group(process: subprocess.Popen) -> None:
    """Stop/reap the launched session, including descendants surviving the shell."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def derive_scopes(status: dict, report: dict | None = None) -> dict:
    """Keep attempted, interrupted and optional scopes distinct on every exit path."""
    stages = status["stages"]

    def combine(values: list[str]) -> str:
        if all(value == "not_run" for value in values):
            return "not_run"
        for value in ("interrupted", "timeout", "fail", "running"):
            if value in values:
                return "incomplete" if value == "running" else value
        return "pass" if all(value == "pass" for value in values) else "incomplete"

    result = {"smoke": stages["smoke"]["status"], "numerical": "not_run", "hardware": "not_run"}
    if stages["study"]["status"] != "not_run":
        numerical = [stages[key]["status"] for key in ("study", "audit", "figures", "original_check")]
        observed = report.get("scope", {}).get("numerical") if report else None
        numerical.append(observed if observed in ("pass", "fail") else stages["independent_check"]["status"])
        result["numerical"] = combine(numerical)
    if stages["hardware"]["status"] != "not_run":
        hardware = [stages[key]["status"] for key in ("hardware", "hardware_check")]
        observed = report.get("scope", {}).get("hardware") if report else None
        hardware.append(observed if observed in ("pass", "fail", "not_run") else stages["independent_check"]["status"])
        result["hardware"] = combine(hardware)
    return result


def source_inventory(source: Path, lock: dict) -> dict:
    expected = lock["files"]
    observed = {}
    for relative, digest in expected.items():
        path = source / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing/unsafe source file: {relative}")
        actual = sha256(path)
        if actual != digest:
            raise ValueError(f"Source SHA-256 differs: {relative}")
        observed[relative] = actual
    return observed


def extract_source(repository: Path, destination: Path, lock: dict) -> dict:
    actual = checked_output(["git", "rev-parse", "HEAD"], repository)
    if actual != lock["commit"]:
        raise ValueError(f"Expected HEAD {lock['commit']}; found {actual}")
    if checked_output(["git", "status", "--porcelain", "--untracked-files=no"], repository):
        raise ValueError("Source checkout has modified tracked files; use a clean checkout")
    tree = checked_output(["git", "rev-parse", "HEAD^{tree}"], repository)
    if tree != lock["tree"]:
        raise ValueError("Source tree does not match the locked tree")
    data = subprocess.check_output(["git", "archive", "--format=tar", lock["commit"]],
                                   cwd=repository, timeout=30)
    destination.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for member in archive.getmembers():
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unexpected source archive member: {member.name}")
        archive.extractall(destination, filter="data")
    found = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
    if found != set(lock["files"]):
        raise ValueError("Extracted source file list differs from the locked inventory")
    source_inventory(destination, lock)
    return {"commit": actual, "tree": tree, "tracked_files": len(found),
            "archive_sha256": __import__("hashlib").sha256(data).hexdigest(),
            "checkout_clean": True, "fresh_snapshot": True,
            "method": "git archive of exact commit; untracked checkout outputs excluded"}


def environment_details() -> dict:
    data = {"python": sys.version, "executable": sys.executable,
            "implementation": platform.python_implementation(), "platform": platform.platform(),
            "machine": platform.machine(), "processor": platform.processor(),
            "logical_cpus": os.cpu_count(), "assertions_enabled": __debug__,
            "binary64_mantissa_bits": sys.float_info.mant_dig,
            "gradual_underflow_probe": math.ulp(0.0) > 0.0,
            "execution_environment": THREAD_ENV,
            "ci": {key: os.environ[key] for key in (
                "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_WORKFLOW", "GITHUB_RUN_ID",
                "GITHUB_RUN_ATTEMPT", "GITHUB_REF", "GITHUB_EVENT_NAME", "RUNNER_OS",
                "RUNNER_ARCH", "ImageOS", "ImageVersion") if key in os.environ}}
    for name, command in (("gcc", ["gcc", "--version"]), ("git", ["git", "--version"]),
                          ("cpu", ["lscpu"])):
        try:
            data[name] = checked_output(command)
        except (OSError, subprocess.SubprocessError) as exc:
            data[name] = {"unavailable": str(exc)}
    data["packages"] = {}
    for name in ("numpy", "scipy", "pandas", "matplotlib", "python-flint", "daqp",
                 "amaranth", "amaranth-yosys", "yowasp-yosys", "yowasp-nextpnr-ecp5"):
        try:
            data["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            data["packages"][name] = None
    return data


def verify_dependencies(source: Path, hardware: bool) -> dict:
    mismatches = []
    versions = {}
    paths = [source / "requirements.txt"]
    if hardware:
        paths.append(source / "rtl" / "requirements.txt")
    for path in paths:
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name, expected = line.split("==")
            try:
                actual = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                actual = None
            versions[name] = {"expected": expected, "observed": actual}
            if actual != expected:
                mismatches.append(f"{name}: expected {expected}, found {actual}")
    if platform.python_implementation() != "CPython" or sys.version_info[:2] != (3, 12):
        mismatches.append("The numerical profile requires CPython 3.12")
    if mismatches:
        raise ValueError("Dependency profile mismatch: " + "; ".join(mismatches))
    return versions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Clean local Git checkout; never modified")
    parser.add_argument("--out", required=True, type=Path, help="New or empty evidence directory")
    parser.add_argument("--mode", choices=("quick", "full", "full-hardware"), default="quick")
    parser.add_argument("--timeout-seconds", type=int, default=18000)
    args = parser.parse_args()
    repository, out = args.source.resolve(), args.out.resolve()
    if args.timeout_seconds < 1:
        parser.error("--timeout-seconds must be positive")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error("--out must be new or empty; old evidence is never overwritten")
    if out == repository or repository in out.parents:
        parser.error("--out must be outside the source checkout")
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir()
    (out / "provenance").mkdir()
    lock = json.loads((HERE / "source.lock.json").read_text())
    shutil.copyfile(HERE / "source.lock.json", out / "provenance" / "source.lock.json")
    script_hashes = {p.name: sha256(p) for p in sorted(HERE.glob("*.py"))}
    write_json(out / "provenance" / "verifier_initial_sha256.json", script_hashes)
    shutil.copyfile(Path(__file__), out / "provenance" / "runner-executed.py")
    shutil.copyfile(HERE / "integrity.py", out / "provenance" / "integrity.py")
    status = {"schema_version": 1, "mode": args.mode, "started_at_utc": now(),
              "completed_at_utc": None, "execution_status": "running",
              "source_expected_commit": lock["commit"], "source_observed": None,
              "scope": {"smoke": "not_run", "numerical": "not_run", "hardware": "not_run"},
              "stages": {name: {"status": "not_run", "returncode": None} for name in STAGES},
              "failures": [], "time_limit_seconds": args.timeout_seconds,
              "notes": ["Expected counts are in the checker contract, not execution evidence.",
                        "SHA-256 is artifact integrity, not a proof of numerical correctness."]}
    start = time.monotonic()
    deadline = start + args.timeout_seconds
    source = out / "source"
    env = os.environ.copy()
    env.update(THREAD_ENV)
    # Keep `python` used by the unmodified upstream script on the current interpreter.
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    active_process = None

    def save() -> None:
        write_json(out / "run.json", status)

    def operation(name, function):
        stage = status["stages"][name]
        stage.update(status="running", started_at_utc=now())
        save()
        result = function()
        stage.update(status="pass", returncode=0, completed_at_utc=now())
        save()
        return result

    def run_stage(name: str, command: list[str], cwd: Path) -> bool:
        nonlocal active_process
        stage = status["stages"][name]
        stage.update(status="running", started_at_utc=now(), command=command,
                     working_directory=str(cwd), log=f"logs/{name}.log")
        save()
        print(f"[{now()}] {name}: {' '.join(command)}", flush=True)
        began = time.monotonic()
        remaining = deadline - began
        try:
            if remaining <= 0:
                stage.update(status="timeout", returncode=124)
                (out / stage["log"]).write_text("Global execution deadline reached before stage.\n")
            else:
                with (out / stage["log"]).open("w", encoding="utf-8") as log:
                    active_process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                                      stderr=subprocess.STDOUT, start_new_session=True)
                    try:
                        returncode = active_process.wait(timeout=remaining)
                        stage.update(status="pass" if returncode == 0 else "fail", returncode=returncode)
                    except subprocess.TimeoutExpired:
                        terminate_process_group(active_process)
                        stage.update(status="timeout", returncode=124)
                        log.write("\nVerification wrapper stopped this stage at its deadline.\n")
                    except BaseException:
                        # A cancelled parent must not seal files while children keep writing.
                        terminate_process_group(active_process)
                        raise
                    finally:
                        active_process = None
        except OSError as exc:
            stage.update(status="fail", returncode=127, error=str(exc))
        finally:
            stage.update(completed_at_utc=now(), duration_seconds=round(time.monotonic() - began, 6))
            save()
        if stage["status"] != "pass":
            status["failures"].append({"stage": name, "status": stage["status"], "returncode": stage["returncode"]})
        print(f"[{now()}] {name}: {stage['status']} ({stage['duration_seconds']:.2f}s)", flush=True)
        return stage["status"] == "pass"

    def interrupted(signum, frame):
        raise KeyboardInterrupt(f"Received signal {signum}")

    signal.signal(signal.SIGTERM, interrupted)
    save()
    try:
        if not __debug__ or os.environ.get("PYTHONOPTIMIZE", "") not in ("", "0"):
            raise ValueError("Python assertions must be active; unset PYTHONOPTIMIZE and omit -O")
        if sys.float_info.mant_dig != 53 or math.ulp(0.0) <= 0:
            raise ValueError("IEEE binary64 and gradual underflow are required")
        status["source_observed"] = operation("source", lambda: extract_source(repository, source, lock))

        def capture_environment():
            details = environment_details()
            write_json(out / "provenance" / "environment.json", details)
            try:
                (out / "provenance" / "pip-freeze.txt").write_text(
                    checked_output([sys.executable, "-m", "pip", "freeze", "--all"]) + "\n")
            except subprocess.SubprocessError as exc:
                (out / "provenance" / "pip-freeze.txt").write_text(f"Unavailable: {exc}\n")
            if args.mode != "quick":
                versions = verify_dependencies(source, args.mode == "full-hardware")
                write_json(out / "provenance" / "dependency_check.json", versions)
                result = subprocess.run([sys.executable, "-c", "import numpy as np; np.show_config()"],
                                        text=True, capture_output=True, env=env, timeout=30)
                (out / "provenance" / "numpy-config.txt").write_text(result.stdout + result.stderr)
                if result.returncode:
                    raise ValueError("NumPy could not be imported")
            return details

        operation("environment", capture_environment)
        smoke_ok = run_stage("smoke", ["bash", "reproduce.sh", "smoke"], source)
        status["scope"]["smoke"] = status["stages"]["smoke"]["status"]
        if args.mode != "quick" and smoke_ok:
            numerical_ok = run_stage("study", ["bash", "reproduce.sh", "study"], source)
            if numerical_ok:
                numerical_ok = run_stage("audit", ["bash", "reproduce.sh", "audit"], source)
            if numerical_ok:
                def verify_figures():
                    expected = {"bisector.pdf", "rate.pdf", "learning.pdf", "time.pdf", "paths.pdf", "blocking.pdf"}
                    observed = {p.name for p in (source / "article").glob("*.pdf")}
                    if observed != expected:
                        raise ValueError(f"Expected six vector figures; found {sorted(observed)}")
                    for name in sorted(expected):
                        path = source / "article" / name
                        if path.stat().st_size <= 100 or not path.read_bytes().startswith(b"%PDF-"):
                            raise ValueError(f"Invalid or empty PDF: {name}")
                    write_json(out / "provenance" / "figures.json", {
                        "status": "pass", "observed_files": {n: sha256(source / "article" / n) for n in sorted(observed)},
                        "validation": "Exact expected filenames, PDF signature and nonzero size; no visual-quality assertion"})
                operation("figures", verify_figures)
            # Run these even after an upstream failure, so incomplete output cannot pass unnoticed.
            run_stage("original_check", ["bash", "reproduce.sh", "check"], source)
            if numerical_ok and args.mode == "full-hardware":
                run_stage("hardware", ["bash", "reproduce.sh", "hardware"], source)
                run_stage("hardware_check", ["bash", "reproduce.sh", "check"], source)
            checker = out / "provenance" / "checker-executed.py"
            shutil.copyfile(HERE / "check_results.py", checker)
            write_json(out / "provenance" / "checker-executed.sha256.json", {"file": checker.name, "sha256": sha256(checker)})
            run_stage("independent_check", [sys.executable, str(checker),
                      "--results", str(source / "results"), "--output", str(out / "independent-check.json"),
                      "--hardware", "required" if args.mode == "full-hardware" else "excluded"], source)
        operation("source_unchanged", lambda: source_inventory(source, lock))
    except (Exception, KeyboardInterrupt) as exc:
        if active_process is not None:
            terminate_process_group(active_process)
        status["failures"].append({"stage": "wrapper", "type": type(exc).__name__, "message": str(exc)})
        for stage in status["stages"].values():
            if stage["status"] == "running":
                stage.update(status="interrupted" if isinstance(exc, KeyboardInterrupt) else "fail",
                             completed_at_utc=now(), returncode=130 if isinstance(exc, KeyboardInterrupt) else 1)
        print(f"Verification stopped: {exc}", file=sys.stderr, flush=True)
    finally:
        required = ["source", "environment", "smoke", "source_unchanged"]
        if args.mode != "quick":
            required += ["study", "audit", "figures", "original_check", "independent_check"]
        if args.mode == "full-hardware":
            required += ["hardware", "hardware_check"]
        independent_report = None
        if (out / "independent-check.json").is_file():
            try:
                independent_report = json.loads((out / "independent-check.json").read_text())
            except (OSError, ValueError):
                pass
        status["scope"] = derive_scopes(status, independent_report)
        passed = not status["failures"] and all(status["stages"][s]["status"] == "pass" for s in required)
        status["execution_status"] = "pass" if passed else "fail"
        status["completed_at_utc"] = now()
        status["duration_seconds"] = round(time.monotonic() - start, 6)
        save()
        summary = ["# Directional-MPC execution evidence", "", f"Mode: `{args.mode}`",
                   f"Source: `{lock['commit']}`", f"Execution: **{status['execution_status']}**", "",
                   "| Stage | Status | Exit code |", "|---|---|---|"]
        summary += [f"| {name} | {stage['status']} | {stage['returncode']} |"
                    for name, stage in status["stages"].items()]
        summary += ["", "A quick pass covers seven scalar cases only. Full numerical and hardware",
                    "statuses are separate. Missing or unexecuted stages are never counted as passes.",
                    "", "Timings are observations from this machine, not portable acceptance thresholds.", ""]
        (out / "SUMMARY.md").write_text("\n".join(summary), encoding="utf-8")
        try:
            # Compiled output is retained, but transient bytecode is not scientific evidence.
            for cache in source.rglob("__pycache__") if source.exists() else ():
                shutil.rmtree(cache)
            write_manifest(out)
        except (OSError, ValueError) as exc:
            status["execution_status"] = "fail"
            status["failures"].append({"stage": "checksums", "message": str(exc)})
            save()
            summary[4] = "Execution: **fail**"
            summary += [f"Evidence could not be sealed: {exc}", ""]
            (out / "SUMMARY.md").write_text("\n".join(summary), encoding="utf-8")
            passed = False
        print(f"Evidence: {out}\nOverall: {status['execution_status']}", flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
