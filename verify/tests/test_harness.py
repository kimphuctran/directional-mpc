"""Failure-injection tests for evidence integrity and safe collection."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

VERIFY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VERIFY))
from integrity import sha256, verify_manifest, write_manifest
from run import STAGES, derive_scopes


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        (self.evidence / "observed.json").write_text('{"observed":7}\n')
        (self.evidence / "space name.txt").write_text("scalar evidence\n")
        write_manifest(self.evidence)

    def tearDown(self):
        self.temporary.cleanup()

    def test_inventory_accepts_unchanged_files_and_spaces(self):
        self.assertEqual(len(verify_manifest(self.evidence)), 2)

    def test_changed_observation_is_detected(self):
        (self.evidence / "observed.json").write_text('{"observed":999}\n')
        with self.assertRaisesRegex(ValueError, "changed"):
            verify_manifest(self.evidence)

    def test_missing_file_is_detected(self):
        (self.evidence / "observed.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            verify_manifest(self.evidence)

    def test_unlisted_file_is_detected(self):
        (self.evidence / "unlisted.csv").write_text("1\n")
        with self.assertRaisesRegex(ValueError, "extra"):
            verify_manifest(self.evidence)

    def test_path_traversal_is_rejected(self):
        (self.evidence / "SHA256SUMS").write_text("0" * 64 + "  ../secret\n")
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            verify_manifest(self.evidence)

    def test_duplicate_manifest_entry_is_rejected(self):
        manifest = self.evidence / "SHA256SUMS"
        manifest.write_text(manifest.read_text() * 2)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            verify_manifest(self.evidence)

    def test_symlink_is_rejected(self):
        (self.evidence / "alias").symlink_to(self.evidence / "observed.json")
        with self.assertRaisesRegex(ValueError, "Symlinks"):
            verify_manifest(self.evidence)

    def test_existing_evidence_is_never_overwritten(self):
        before = (self.evidence / "observed.json").read_bytes()
        result = subprocess.run([sys.executable, str(VERIFY / "run.py"),
                                 "--source", str(self.root / "nonexistent"),
                                 "--out", str(self.evidence)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--out must be new or empty", result.stderr)
        self.assertEqual((self.evidence / "observed.json").read_bytes(), before)

    def test_failed_setup_is_archived_as_not_run(self):
        logs = self.root / "ci-logs"
        logs.mkdir()
        (logs / "install.log").write_text("installation deliberately failed\n")
        output = self.root / "artifacts"
        result = subprocess.run([sys.executable, str(VERIFY / "archive_run.py"),
                                 "--run-dir", str(self.root / "missing-run"),
                                 "--output-dir", str(output), "--label", "failure-test",
                                 "--extra-dir", str(logs)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads((output / "failure-test-run.json").read_text())
        self.assertEqual(state["execution_status"], "not_run")
        self.assertEqual(state["scope"]["numerical"], "not_run")
        with tarfile.open(output / "directional-mpc-failure-test.tar.gz") as archive:
            names = archive.getnames()
        self.assertTrue(any(name.endswith("ci-logs/install.log") for name in names))
        self.assertTrue(any(name.endswith("SHA256SUMS") for name in names))

    def test_collector_does_not_reseal_tampered_evidence(self):
        (self.evidence / "observed.json").write_text("tampered\n")
        output = self.root / "artifacts"
        result = subprocess.run([sys.executable, str(VERIFY / "archive_run.py"),
                                 "--run-dir", str(self.evidence),
                                 "--output-dir", str(output), "--label", "tampered"],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((output / "directional-mpc-tampered.tar.gz").exists())

    def test_collector_cannot_write_into_sealed_run(self):
        result = subprocess.run([sys.executable, str(VERIFY / "archive_run.py"),
                                 "--run-dir", str(self.evidence),
                                 "--output-dir", str(self.evidence / "archives"),
                                 "--label", "nested"], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be outside", result.stderr)
        verify_manifest(self.evidence)

    def test_export_omits_tracked_inputs_but_preserves_evidence_and_licence(self):
        """Synthetic packaging fixture; no scientific observations are invented."""
        tracked = {
            "reproduce.sh": b"# Synthetic packaging fixture; not experiment code.\n",
            "native/daqp/LICENSE": b"Synthetic third-party licence preservation fixture.\n",
        }
        for relative, content in tracked.items():
            path = self.evidence / "source" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        generated = self.evidence / "source" / "results" / "fixture.csv"
        generated.parent.mkdir(parents=True)
        generated.write_text("synthetic_fixture\n1\n")
        binary = self.evidence / "source" / "native" / "core"
        binary.write_bytes(b"synthetic compiled-output fixture\0")
        provenance = self.evidence / "provenance"
        provenance.mkdir()
        lock = {"repository": "https://example.invalid/synthetic-source.git",
                "commit": "1" * 40,
                "files": {name: sha256(self.evidence / "source" / name) for name in tracked}}
        (provenance / "source.lock.json").write_text(json.dumps(lock))
        (self.evidence / "run.json").write_text(json.dumps({
            "execution_status": "not_run", "fixture": "Packaging test only"}))
        write_manifest(self.evidence)
        before = verify_manifest(self.evidence)
        manifest_bytes = (self.evidence / "SHA256SUMS").read_bytes()
        output = self.root / "artifacts"
        result = subprocess.run([sys.executable, str(VERIFY / "archive_run.py"),
                                 "--run-dir", str(self.evidence),
                                 "--output-dir", str(output), "--label", "export-test"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(verify_manifest(self.evidence), before)
        self.assertEqual((self.evidence / "SHA256SUMS").read_bytes(), manifest_bytes)
        for relative, content in tracked.items():
            self.assertEqual((self.evidence / "source" / relative).read_bytes(), content)
        unpacked = self.root / "unpacked"
        with tarfile.open(output / "directional-mpc-export-test.tar.gz") as archive:
            archive.extractall(unpacked, filter="data")
        bundle = unpacked / "directional-mpc-export-test"
        exported = bundle / "run"
        for relative in tracked:
            self.assertFalse((exported / "source" / relative).exists())
        self.assertEqual((exported / "source/results/fixture.csv").read_bytes(), generated.read_bytes())
        self.assertEqual((exported / "source/native/core").read_bytes(), binary.read_bytes())
        self.assertEqual((exported / "provenance/third-party-licenses/DAQP_LICENSE.txt").read_bytes(),
                         tracked["native/daqp/LICENSE"])
        self.assertEqual((exported / "provenance/original-full-run.SHA256SUMS").read_bytes(), manifest_bytes)
        metadata = json.loads((exported / "EXPORT.json").read_text())
        self.assertEqual(metadata["source_repository"], lock["repository"])
        self.assertEqual(metadata["source_commit"], lock["commit"])
        self.assertEqual(metadata["omitted_tracked_source_count"], 2)
        self.assertTrue(metadata["original_run_manifest"]["verified_before_copy"])
        self.assertFalse(metadata["original_run_modified"])
        verify_manifest(exported)
        verify_manifest(bundle)

    def test_export_rejects_unsafe_source_lock_paths(self):
        provenance = self.evidence / "provenance"
        provenance.mkdir()
        (provenance / "source.lock.json").write_text(json.dumps({
            "files": {"../../outside-canary": "0" * 64}}))
        canary = self.root / "outside-canary"
        canary.write_text("must stay unchanged\n")
        write_manifest(self.evidence)
        before = verify_manifest(self.evidence)
        output = self.root / "artifacts"
        result = subprocess.run([sys.executable, str(VERIFY / "archive_run.py"),
                                 "--run-dir", str(self.evidence),
                                 "--output-dir", str(output), "--label", "unsafe-path"],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsafe source-lock path", result.stderr)
        self.assertEqual(canary.read_text(), "must stay unchanged\n")
        self.assertEqual(verify_manifest(self.evidence), before)
        self.assertFalse((output / "directional-mpc-unsafe-path.tar.gz").exists())


class ScopeReportingTests(unittest.TestCase):
    @staticmethod
    def status(**changes):
        stages = {name: {"status": "not_run"} for name in STAGES}
        for name, value in changes.items():
            stages[name]["status"] = value
        return {"mode": "full-hardware", "stages": stages}

    def test_interrupted_study_is_not_reported_as_unexecuted(self):
        state = self.status(smoke="pass", study="interrupted")
        self.assertEqual(derive_scopes(state), {
            "smoke": "pass", "numerical": "interrupted", "hardware": "not_run"})

    def test_interrupted_hardware_retains_attempted_scope(self):
        state = self.status(smoke="pass", study="pass", audit="pass", figures="pass",
                            original_check="pass", hardware="interrupted")
        scopes = derive_scopes(state)
        self.assertEqual(scopes["hardware"], "interrupted")
        self.assertEqual(scopes["numerical"], "incomplete")

    def test_hardware_only_failure_preserves_numerical_pass(self):
        state = self.status(**{name: "pass" for name in STAGES})
        for name in ("hardware", "hardware_check", "independent_check"):
            state["stages"][name]["status"] = "fail"
        report = {"overall_status": "fail", "scope": {
            "numerical": "pass", "hardware": "fail"}}
        self.assertEqual(derive_scopes(state, report), {
            "smoke": "pass", "numerical": "pass", "hardware": "fail"})


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("git"),
                     "The process-group regression uses Linux /proc and Git")
class InterruptedRunTests(unittest.TestCase):
    @staticmethod
    def process_is_live(pid):
        try:
            # A killed orphan may await reaping by the container's PID 1.
            # Zombies cannot write data and do not count as surviving workers.
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            return fields[0] not in {"Z", "X"}
        except FileNotFoundError:
            return False

    def test_sigterm_stops_descendants_before_sealing_evidence(self):
        """Use a clearly synthetic Git fixture; no scientific source/results are substituted."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = root / "fixture"
            fixture.mkdir()
            harness = root / "harness"
            harness.mkdir()
            evidence = root / "evidence"
            for name in ("run.py", "integrity.py"):
                shutil.copyfile(VERIFY / name, harness / name)
            worker = (
                "import os, signal, time\n"
                "from pathlib import Path\n"
                "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "Path('grandchild.pid').write_text(str(os.getpid()))\n"
                "while True:\n"
                "    with open('heartbeat.txt', 'a') as stream: stream.write('.')\n"
                "    time.sleep(0.02)\n"
            )
            child = (
                "import os, subprocess, sys, time\n"
                "from pathlib import Path\n"
                "Path('child.pid').write_text(str(os.getpid()))\n"
                f"subprocess.Popen([sys.executable, '-u', '-c', {worker!r}])\n"
                "while True: time.sleep(0.05)\n"
            )
            (fixture / "reproduce.sh").write_text(
                "#!/usr/bin/env bash\nset -euo pipefail\nexec python fixture_child.py\n")
            (fixture / "fixture_child.py").write_text(child)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Harness Test", "-c", "user.email=test@example.invalid",
                     *args], cwd=fixture, text=True, stderr=subprocess.STDOUT).strip()

            git("init", "-q")
            git("add", "reproduce.sh", "fixture_child.py")
            git("commit", "-qm", "Synthetic cancellation fixture; not a scientific experiment")
            lock = {"schema_version": 1, "commit": git("rev-parse", "HEAD"),
                    "tree": git("rev-parse", "HEAD^{tree}"),
                    "files": {name: sha256(fixture / name)
                              for name in ("reproduce.sh", "fixture_child.py")}}
            (harness / "source.lock.json").write_text(json.dumps(lock))
            process = subprocess.Popen(
                [sys.executable, str(harness / "run.py"), "--source", str(fixture),
                 "--out", str(evidence), "--mode", "quick", "--timeout-seconds", "60"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            descendant_pids = []
            try:
                ready = evidence / "source" / "grandchild.pid"
                heartbeat = evidence / "source" / "heartbeat.txt"
                deadline = time.monotonic() + 30
                while not (ready.is_file() and heartbeat.is_file()):
                    if process.poll() is not None:
                        self.fail(f"Fixture exited before signal injection: {process.communicate()[0]}")
                    if time.monotonic() > deadline:
                        self.fail("Fixture did not start its descendant within 30 seconds")
                    time.sleep(0.02)
                descendant_pids = [int((evidence / "source" / name).read_text())
                                   for name in ("child.pid", "grandchild.pid")]
                process.send_signal(signal.SIGTERM)
                output, _ = process.communicate(timeout=15)
                self.assertNotEqual(process.returncode, 0, output)
                status = json.loads((evidence / "run.json").read_text())
                self.assertEqual(status["execution_status"], "fail")
                self.assertEqual(status["stages"]["smoke"]["status"], "interrupted")
                self.assertEqual(status["scope"]["smoke"], "interrupted")
                deadline = time.monotonic() + 2
                while any(self.process_is_live(pid) for pid in descendant_pids) and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertFalse(any(self.process_is_live(pid) for pid in descendant_pids), output)
                before = heartbeat.read_bytes()
                verify_manifest(evidence)
                time.sleep(0.10)
                self.assertEqual(heartbeat.read_bytes(), before)
                verify_manifest(evidence)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=5)
                for pid in descendant_pids:
                    if self.process_is_live(pid):
                        os.kill(pid, signal.SIGKILL)


if __name__ == "__main__":
    unittest.main()
