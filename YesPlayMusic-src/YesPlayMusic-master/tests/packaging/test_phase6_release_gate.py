import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

MODULE = Path(__file__).with_name("phase6_release_gate.py")
spec = importlib.util.spec_from_file_location("phase6_release_gate", MODULE)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReleaseGateTests(unittest.TestCase):
    def test_missing_reports_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(module.run(root, root / "TEST_RESULTS.json", root / "SHA256SUMS.txt"), 1)

    def test_manual_pass_without_execution_record_is_not_trusted(self):
        with tempfile.TemporaryDirectory() as temporary:
            errors = module.execution_record_errors(Path(temporary), "linux-functional-matrix", {
                "status": "PASS", "evidence": ["reports/manual-note.txt"]
            })
        self.assertTrue(any("lacks an execution provenance record" in error for error in errors))
        self.assertIn("test-isolation", module.REQUIRED)

    def test_manifest_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "reports").mkdir()
            (root / "checksums").mkdir()
            result = {"releaseStatus": "Development Build", "requiredChecks": {}, "artifacts": {}}
            results = root / "reports/TEST_RESULTS.json"
            results.write_text(json.dumps(result), encoding="utf-8")
            manifest = root / "checksums/SHA256SUMS.txt"
            manifest.write_text(f"{'0' * 64}  ../outside.AppImage\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(module.run(root, results, manifest, module.sha256(results)), 1)
            self.assertIn("unsafe or duplicate checksum path", errors.getvalue())

    def test_blocked_required_check_cannot_pass_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "reports").mkdir()
            (root / "checksums").mkdir()
            result = {"releaseStatus": "Ready for Release", "requiredChecks": {"linux-functional-matrix": {"status": "BLOCKED"}}, "artifacts": {}}
            results = root / "reports/TEST_RESULTS.json"
            results.write_text(json.dumps(result), encoding="utf-8")
            manifest = root / "checksums/SHA256SUMS.txt"
            manifest.write_text("", encoding="utf-8")
            self.assertEqual(module.run(root, results, manifest, module.sha256(results)), 1)


    def write_release_fixture(self, root):
        def write(relative, data):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return module.sha256(target)

        source = write("source/SOURCE-SHA256SUMS.txt", b"synthetic snapshot only\n")
        log = write("logs/test.log", b"synthetic runner output\n")
        runner = write("logs/runner.sh", b"synthetic runner\n")
        names = {"deb": "linux/aria_0.4.10_amd64.deb", "appimage": "linux/Aria-0.4.10-linux-x86_64.AppImage"}
        hashes = {kind: write(name, f"synthetic {kind}".encode()) for kind, name in names.items()}
        checks = {}
        for name, scope in module.REQUIRED.items():
            execution = {
                "runId": "synthetic-run", "environmentId": "synthetic-vm",
                "command": ["logs/runner.sh", name], "exitCode": 0,
                "runner": "logs/runner.sh", "runnerSha256": runner,
                "sourceSnapshotSha256": source, "rawLog": "logs/test.log", "rawLogSha256": log,
                "startedAt": "2026-12-05T00:00:00+00:00", "finishedAt": "2026-12-05T08:00:00+00:00",
            }
            if name == "test-isolation":
                execution["isolationBoundary"] = {
                    "kind": "disposable-vm", "hostNetwork": False, "hostHomeMounted": False, "hostDbusMounted": False,
                }
            checks[name] = {"status": "PASS", "artifact": scope, "execution": execution,
                            "evidence": ["logs/test.log", "logs/runner.sh"],
                            "evidenceSha256": {"logs/test.log": log, "logs/runner.sh": runner}}
            if scope == "both":
                checks[name]["artifactSha256"] = hashes.copy()
            elif scope in hashes:
                checks[name]["artifactSha256"] = {scope: hashes[scope]}
        write("checksums/SHA256SUMS.txt", "".join(f"{hashes[k]}  {v}\n" for k, v in names.items()).encode())
        (root / "reports").mkdir()
        return {
            "releaseStatus": "Ready for Release", "requiredChecks": checks,
            "artifacts": {kind: {"file": name, "sha256": hashes[kind], "sourceSnapshotSha256": source}
                          for kind, name in names.items()},
        }

    def run_fixture(self, root, report):
        results = root / "reports/TEST_RESULTS.json"
        results.write_text(json.dumps(report), encoding="utf-8")
        with redirect_stderr(io.StringIO()) as errors, redirect_stdout(io.StringIO()):
            result = module.run(root, results, root / "checksums/SHA256SUMS.txt", module.sha256(results))
        return result, errors.getvalue()

    def test_matching_synthetic_records_pass_consistency_checks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(self.run_fixture(root, self.write_release_fixture(root)), (0, ""))

    def test_parity_requires_both_packages_and_forbids_not_applicable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self.write_release_fixture(root)
            checks = report["requiredChecks"]
            del checks["feature-parity"]["artifactSha256"]["deb"]
            checks["login-account-e2e"]["status"] = "N/A"
            status, details = self.run_fixture(root, report)
            self.assertEqual(status, 1)
            self.assertIn("feature-parity must record verified artifact SHA-256", details)
            self.assertIn("login-account-e2e status is N/A, not PASS", details)

    def test_stale_source_short_soak_modified_runner_and_artifact_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self.write_release_fixture(root)
            checks = report["requiredChecks"]
            checks["feature-parity"]["execution"]["sourceSnapshotSha256"] = "0" * 64
            checks["eight-hour-stability"]["execution"]["finishedAt"] = "2026-12-05T07:59:59+00:00"
            (root / "logs/runner.sh").write_bytes(b"changed runner")
            (root / report["artifacts"]["deb"]["file"]).write_bytes(b"changed .deb")
            status, details = self.run_fixture(root, report)
            self.assertEqual(status, 1)
            for message in ("feature-parity used a different source snapshot", "eight-hour-stability execution is shorter than 8 hours",
                            "runner SHA-256 does not match the execution record", "final deb artifact SHA-256 does not match"):
                self.assertIn(message, details)

    def test_results_cannot_be_edited_after_external_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self.write_release_fixture(root)
            results = root / "reports/TEST_RESULTS.json"
            manifest = root / "checksums/SHA256SUMS.txt"
            results.write_text(json.dumps(report), encoding="utf-8")
            recorded = module.sha256(results)
            with redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(module.run(root, results, manifest), 1)
            self.assertIn("independently archived TEST_RESULTS.json SHA-256 is required", errors.getvalue())
            report["requiredChecks"]["original-feature-baseline"]["execution"]["environmentId"] = "edited-after-archive"
            results.write_text(json.dumps(report), encoding="utf-8")
            with redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(module.run(root, results, manifest, recorded), 1)
            self.assertIn("does not match the independently archived SHA-256", errors.getvalue())

    def test_evidence_paths_are_platform_independently_relative(self):
        for path in ("../outside.log", "/tmp/outside.log", "C:/outside.log", r"logs\outside.log", "logs//run.log"):
            self.assertIsNone(module.relative_path(path))
        self.assertIsNotNone(module.relative_path("logs/run.log"))

if __name__ == "__main__":
    unittest.main()
