#!/usr/bin/env python3
"""Fail-closed Linux release gate for final artifacts and required Phase 6 evidence."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

REQUIRED = {
    "test-isolation": "both",
    "package-input-state-exclusion": "both",
    "linux-functional-matrix": "both",
    "feature-parity": "both",
    "original-feature-baseline": "source",
    "login-account-e2e": "both",
    "login-state-recovery": "both",
    "download-file-validation": "both",
    "provider-quality-audio-e2e": "both",
    "backend-api-business-parity": "both",
    "settings-and-data-parity": "both",
    "provider-failure-recovery": "both",
    "historical-cache-migration": "both",
    "audio-full-regression": "both",
    "security-packaged-regression": "both",
    "deb-system-install-upgrade-uninstall": "deb",
    "deb-installed-gui-regression": "deb",
    "appimage-standard-fuse-regression": "appimage",
    "docker-clean-environment": "both",
    "native-linux-desktop-compatibility": "both",
    "eight-hour-stability": "appimage",
    "license-and-sbom-review": "source",
    "performance-budgets-or-user-approval": "both",
    "final-artifact-regression": "both",
}
ARTIFACTS = {
    "deb": re.compile(r"^linux/aria_[0-9][A-Za-z0-9.+~-]*_amd64\.deb$"),
    "appimage": re.compile(r"^linux/Aria-[0-9][A-Za-z0-9.+~-]*-linux-x86_64\.AppImage$"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message: str) -> None:
    print(f"BLOCKED: {message}", file=sys.stderr)


def relative_path(value: object) -> PurePosixPath | None:
    if not isinstance(value, str) or re.search(r"[\\:\x00-\x1f]", value):
        return None
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        return None
    return path


def contained_path(root: Path, relative: PurePosixPath) -> Path | None:
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            return None
    return current if current.resolve().is_relative_to(root.resolve()) else None


def execution_record_errors(root: Path, name: str, check: dict[str, object], source_sha256: str | None = None) -> list[str]:
    errors = []
    execution = check.get("execution")
    if not isinstance(execution, dict):
        return [f"{name} lacks an execution provenance record"]
    for field in ("runId", "environmentId"):
        value = execution.get(field)
        if not isinstance(value, str) or not 8 <= len(value) <= 128:
            errors.append(f"{name} execution record has invalid {field}")
    for field in ("runnerSha256", "sourceSnapshotSha256", "rawLogSha256"):
        value = execution.get(field)
        if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", value):
            errors.append(f"{name} execution record has invalid {field}")
    command = execution.get("command")
    if not isinstance(command, list) or not command or any(not isinstance(part, str) or not part for part in command):
        errors.append(f"{name} execution record lacks the exact command")
    if source_sha256 is not None and execution.get("sourceSnapshotSha256") != source_sha256:
        errors.append(f"{name} used a different source snapshot")
    if type(execution.get("exitCode")) is not int or execution["exitCode"] != 0:
        errors.append(f"{name} execution exitCode is not 0")
    timestamps = []
    for field in ("startedAt", "finishedAt"):
        value = execution.get(field)
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else None
            if timestamp is None or timestamp.tzinfo is None:
                raise ValueError
            timestamps.append(timestamp)
        except ValueError:
            errors.append(f"{name} execution record has invalid timezone-aware {field}")
    if len(timestamps) == 2:
        elapsed = (timestamps[1] - timestamps[0]).total_seconds()
        if elapsed < 0:
            errors.append(f"{name} execution finishedAt precedes startedAt")
        elif name == "eight-hour-stability" and elapsed < 8 * 60 * 60:
            errors.append(f"{name} execution is shorter than 8 hours")

    evidence = check.get("evidence")
    for key in ("rawLog", "runner"):
        value = execution.get(key)
        relative = relative_path(value)
        if relative is None or not isinstance(evidence, list) or value not in evidence:
            errors.append(f"{name} execution {key} must be a safe path listed as evidence")
            continue
        candidate = contained_path(root, relative)
        digest = execution.get(f"{key}Sha256")
        if candidate is None or not candidate.is_file() or candidate.stat().st_size == 0:
            errors.append(f"{name} execution {key} is missing, empty, or linked")
        elif isinstance(digest, str) and re.fullmatch(r"[a-fA-F0-9]{64}", digest) and sha256(candidate) != digest.lower():
            errors.append(f"{name} {key} SHA-256 does not match the execution record")

    if name == "test-isolation":
        boundary = execution.get("isolationBoundary")
        if not isinstance(boundary, dict) or boundary.get("kind") not in {"docker", "disposable-vm"}:
            errors.append("test-isolation lacks a Docker/disposable-VM boundary record")
        elif boundary.get("hostNetwork") is not False or boundary.get("hostHomeMounted") is not False or boundary.get("hostDbusMounted") is not False:
            errors.append("test-isolation boundary record does not prove host network/HOME/D-Bus separation")
        elif boundary.get("kind") == "docker" and (not isinstance(evidence, list) or boundary.get("containerInspectEvidence") not in evidence):
            errors.append("test-isolation lacks Docker inspect evidence")
    return errors


def run(root: Path, result_path: Path, manifest_path: Path, trusted_results_sha256: str = "") -> int:
    errors = []
    for path in (root, result_path, manifest_path):
        if not path.exists():
            errors.append(f"required path is missing: {path}")
    if errors:
        for error in errors:
            fail(error)
        return 1
    expected_result_files = ((result_path, "reports/TEST_RESULTS.json"), (manifest_path, "checksums/SHA256SUMS.txt"))
    if any(path.absolute() != contained_path(root, PurePosixPath(relative)) for path, relative in expected_result_files):
        fail("results and manifest must be unlinked files in the release tree")
        return 1

    try:
        raw_results = result_path.read_bytes()
        if not re.fullmatch(r"[a-fA-F0-9]{64}", trusted_results_sha256):
            fail("an independently archived TEST_RESULTS.json SHA-256 is required")
            return 1
        if hashlib.sha256(raw_results).hexdigest() != trusted_results_sha256.lower():
            fail("TEST_RESULTS.json does not match the independently archived SHA-256")
            return 1
        results = json.loads(raw_results.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        fail(f"invalid TEST_RESULTS.json: {error}")
        return 1
    if not isinstance(results, dict):
        fail("TEST_RESULTS.json must be an object")
        return 1
    source_manifest = contained_path(root, PurePosixPath("source/SOURCE-SHA256SUMS.txt"))
    source_sha256 = None
    if source_manifest is None or not source_manifest.is_file() or source_manifest.stat().st_size == 0:
        errors.append("source/SOURCE-SHA256SUMS.txt is missing, empty, or linked")
    else:
        source_sha256 = sha256(source_manifest)
    if results.get("releaseStatus") != "Ready for Release":
        errors.append("releaseStatus must be exactly 'Ready for Release'")

    checks = results.get("requiredChecks")
    if not isinstance(checks, dict):
        errors.append("requiredChecks object is missing")
        checks = {}
    for name, expected_artifact in REQUIRED.items():
        check = checks.get(name)
        if not isinstance(check, dict):
            errors.append(f"missing required check: {name}")
            continue
        if check.get("status") != "PASS":
            errors.append(f"{name} status is {check.get('status', 'MISSING')}, not PASS")
            continue
        errors.extend(execution_record_errors(root, name, check, source_sha256))
        if expected_artifact != "source" and check.get("artifact") != expected_artifact:
            errors.append(f"{name} must identify artifact {expected_artifact}")
        if expected_artifact in {"deb", "appimage", "both"}:
            relevant = {"deb", "appimage"} if expected_artifact == "both" else {expected_artifact}
            hashes = check.get("artifactSha256")
            if not isinstance(hashes, dict) or not relevant.issubset(hashes):
                errors.append(f"{name} must record verified artifact SHA-256 for {sorted(relevant)}")
        evidence = check.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"{name} lacks evidence paths")
            continue
        evidence_hashes = check.get("evidenceSha256")
        if not isinstance(evidence_hashes, dict):
            errors.append(f"{name} lacks evidence SHA-256 records")
            continue
        for relative in evidence:
            candidate = relative_path(relative)
            if candidate is None:
                errors.append(f"{name} has an unsafe evidence path")
                continue
            evidence_path = contained_path(root, candidate)
            if evidence_path is None or not evidence_path.is_file() or evidence_path.stat().st_size == 0:
                errors.append(f"{name} evidence is missing, empty, or linked: {relative}")
                continue
            digest = evidence_hashes.get(relative)
            if not isinstance(digest, str) or sha256(evidence_path) != digest:
                errors.append(f"{name} evidence SHA-256 does not match: {relative}")

    artifact_records = results.get("artifacts")
    if not isinstance(artifact_records, dict):
        errors.append("artifacts object is missing")
        artifact_records = {}
    try:
        manifest_lines = manifest_path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        fail(f"cannot read checksum manifest: {error}")
        return 1
    manifest = {}
    for line in manifest_lines:
        match = re.fullmatch(r"([a-fA-F0-9]{64})  (.+)", line)
        if not match:
            if line.strip():
                errors.append(f"malformed checksum line: {line[:120]}")
            continue
        digest, name = match.groups()
        if relative_path(name) is None or name in manifest:
            errors.append(f"unsafe or duplicate checksum path: {name}")
            continue
        manifest[name] = digest.lower()

    for kind, pattern in ARTIFACTS.items():
        artifact = artifact_records.get(kind)
        if not isinstance(artifact, dict):
            errors.append(f"missing final {kind} artifact record")
            continue
        name = artifact.get("file")
        expected_digest = artifact.get("sha256")
        if not isinstance(name, str) or not pattern.fullmatch(name):
            errors.append(f"invalid final {kind} artifact path")
            continue
        if artifact.get("sourceSnapshotSha256") != source_sha256:
            errors.append(f"final {kind} artifact has a different source snapshot")
        artifact_path = contained_path(root, PurePosixPath(name))
        if artifact_path is None or not artifact_path.is_file() or artifact_path.stat().st_size == 0:
            errors.append(f"final {kind} artifact missing or empty: {name}")
            continue
        if not isinstance(expected_digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected_digest):
            errors.append(f"final {kind} artifact record has invalid SHA-256")
            continue
        actual_digest = sha256(artifact_path)
        if actual_digest != expected_digest.lower():
            errors.append(f"final {kind} artifact SHA-256 does not match TEST_RESULTS.json")
        if manifest.get(name) != actual_digest:
            errors.append(f"final {kind} artifact SHA-256 does not match SHA256SUMS.txt")
        for check_name, check in checks.items():
            if isinstance(check, dict) and check.get("status") == "PASS":
                hashes = check.get("artifactSha256", {})
                if isinstance(hashes, dict) and kind in hashes and hashes[kind] != actual_digest:
                    errors.append(f"{check_name} evidence was run against a different {kind} artifact")
    if not any(name.startswith("linux/") for name in manifest):
        errors.append("checksum manifest contains no Linux artifacts")

    if errors:
        for error in errors:
            fail(error)
        return 1
    print("PASS: required Phase 6 Linux checks, final artifact files, and SHA-256 records are consistent.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print("Usage: phase6_release_gate.py <phase6-root> <TEST_RESULTS.json> <SHA256SUMS.txt> <independently-archived-results-sha256>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]))
