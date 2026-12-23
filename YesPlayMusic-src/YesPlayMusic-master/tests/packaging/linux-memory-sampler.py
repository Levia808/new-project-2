#!/usr/bin/env python3
"""Repeatable Linux process-tree PSS/RSS/private-memory sampler for Aria artifacts."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CSV_FIELDS = [
    "timestamp_utc", "elapsed_ms", "scenario", "artifact_sha256", "scope",
    "pid", "ppid", "process_kind", "comm", "rss_kib", "pss_kib",
    "pss_anon_kib", "pss_file_kib", "pss_shmem_kib", "private_clean_kib",
    "private_dirty_kib", "private_kib", "shared_clean_kib", "shared_dirty_kib",
    "anonymous_kib", "swap_kib", "threads", "cpu_percent_one_core",
    "pss_unreadable_processes", "gpu_memory_kib", "js_heap_used_kib",
]


SAFE_GUI_ENV = (
    "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
    "PULSE_SERVER", "PIPEWIRE_REMOTE", "XAUTHORITY", "GDK_BACKEND", "QT_QPA_PLATFORM",
    "LANG", "LC_ALL", "LC_CTYPE", "LD_LIBRARY_PATH", "FONTCONFIG_FILE",
 )


def isolated_environment(scratch: Path, inherited: dict[str, str]) -> dict[str, str]:
    environment = {key: inherited[key] for key in SAFE_GUI_ENV if inherited.get(key)}
    environment.update({
        "HOME": str(scratch / "home"),
        "TMPDIR": str(scratch / "tmp"),
        "XDG_CONFIG_HOME": str(scratch / "xdg-config"),
        "XDG_CACHE_HOME": str(scratch / "xdg-cache"),
        "XDG_DATA_HOME": str(scratch / "xdg-data"),
        "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    })
    return environment


def allocate_loopback_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def wait_for_main_inspector(port: int, process: subprocess.Popen[bytes], timeout: float = 15) -> int:
    deadline = time.monotonic() + timeout
    url = f"http://127.0.0.1:{port}/json/list"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"AppImage exited before main inspector startup with status {process.returncode}")
        try:
            request = urllib.request.Request(url)
            with urllib.request.urlopen(request, timeout=0.5) as response:
                targets = json.loads(response.read())
            if isinstance(targets, list) and any(item.get("type") == "node" for item in targets):
                return port
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        time.sleep(0.1)
    raise RuntimeError("Loopback-only Electron main inspector did not start")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--sha256", required=True, help="Expected AppImage SHA-256")
    parser.add_argument("--scenario", required=True, help="Short label; no credentials or user data")
    parser.add_argument("--output", required=True, type=Path, help="New, non-existing evidence directory")
    parser.add_argument("--duration-seconds", type=int, default=180)
    parser.add_argument("--warmup-seconds", type=int, default=30)
    parser.add_argument("--interval-seconds", type=float, default=1.0)
    parser.add_argument("--node-binary", required=True, type=Path)
    parser.add_argument("--cdp-sampler", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.scenario):
        parser.error("scenario must be a short alphanumeric label")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
        parser.error("sha256 must contain 64 hexadecimal characters")
    if args.duration_seconds < 30 or args.warmup_seconds < 0 or not 0.2 <= args.interval_seconds <= 60:
        parser.error("duration must be >=30s, warmup >=0s, and interval 0.2-60s")
    return args


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_status(path: Path) -> dict[str, str]:
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return {}
    return {line.split(":", 1)[0]: line.split(":", 1)[1].strip()
            for line in lines if ":" in line}


def read_stat(path: Path) -> tuple[int, int, str, int] | None:
    try:
        text = path.read_text(errors="replace")
        tail = text[text.rfind(") ") + 2:].split()
        # tail starts at proc stat field 3 (state); utime/stime are fields 14/15.
        return int(tail[1]), int(tail[11]) + int(tail[12]), tail[0], int(tail[3])
    except (OSError, ValueError, IndexError):
        return None


def process_stats(proc: Path = Path("/proc")) -> dict[int, tuple[int, int, str, int]]:
    stats = {}
    for entry in proc.iterdir():
        if entry.name.isdigit() and (stat := read_stat(entry / "stat")) is not None:
            stats[int(entry.name)] = stat
    return stats


def live_session_pids(session: int, proc: Path = Path("/proc")) -> list[int]:
    return sorted(pid for pid, (_, _, state, sid) in process_stats(proc).items()
                  if sid == session and state not in {"Z", "X"})


def wait_for_session_exit(process: subprocess.Popen[bytes], timeout: float) -> list[int]:
    deadline = time.monotonic() + timeout
    while True:
        process.poll()
        remaining = live_session_pids(process.pid)
        if not remaining or time.monotonic() >= deadline:
            return remaining
        time.sleep(0.1)

def read_smaps(path: Path) -> dict[str, int]:
    values: dict[str, int] = {}
    try:
        for line in path.read_text(errors="replace").splitlines():
            key, sep, remainder = line.partition(":")
            if not sep:
                continue
            value = remainder.strip().split()
            if value and value[0].isdigit():
                values[key] = int(value[0])
    except OSError:
        pass
    return values


def read_process_types(path: Path) -> dict[int, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    result = {}
    for item in data.get("processes", []):
        try:
            result[int(item["id"])] = str(item.get("type", ""))
        except (KeyError, TypeError, ValueError):
            continue
    return result


def classify(pid: int, root_pid: int, comm: str, args: list[str], cdp_type: str = "") -> str:
    lowered = [arg.lower() for arg in args]
    joined = " ".join(lowered)
    if any("python" in Path(arg).name for arg in lowered):
        return "python-runtime"
    normalized_type = cdp_type.lower()
    if "browser" in normalized_type:
        return "electron-main"
    if "renderer" in normalized_type:
        return "renderer"
    if "gpu" in normalized_type:
        return "gpu-process"
    if "network" in normalized_type:
        return "network-service"
    if "utility" in normalized_type:
        return "utility-process"
    if "--type=renderer" in lowered:
        return "renderer"
    if any(arg in ("--type=gpu-process", "--type=gpu") for arg in lowered):
        return "gpu-process"
    if "--type=utility" in lowered:
        if "network.mojom.networkservice" in joined or "network-service" in joined:
            return "network-service"
        return "utility-process"
    if "node-api" in joined or (args and "node" in Path(args[0]).name.lower() and "api" in joined):
        return "node-api"
    if pid == root_pid:
        return "electron-main-or-appimage-launcher"
    if comm.lower() in {"aria", "chrome", "chromium"}:
        return "chromium-child-unclassified"
    return "other-child"


def process_tree(root_pid: int, previous: dict[int, tuple[int, float]], now: float,
                 ticks_per_second: int, process_types: dict[int, str]) -> tuple[list[dict[str, object]], dict[int, tuple[int, float]]]:
    stats = process_stats()
    descendants = {root_pid}
    while True:
        before = len(descendants)
        descendants.update(pid for pid, (ppid, _, _, _) in stats.items() if ppid in descendants)
        if len(descendants) == before:
            break

    result: list[dict[str, object]] = []
    for pid in sorted(descendants & stats.keys()):
        ppid, ticks, state, _ = stats[pid]
        if state in {"Z", "X"}:
            continue
        entry = Path("/proc") / str(pid)
        status = read_status(entry / "status")
        if not status:
            continue
        try:
            args = [arg for arg in (entry / "cmdline").read_bytes().decode(errors="replace").split("\0") if arg]
        except OSError:
            args = []
        comm = status.get("Name", "")
        smaps = read_smaps(entry / "smaps_rollup")
        old = previous.get(pid)
        cpu_percent = ""
        if old and now > old[1] and ticks >= old[0]:
            cpu_percent = round((ticks - old[0]) / ticks_per_second / (now - old[1]) * 100, 4)
        try:
            threads = int(status.get("Threads", ""))
        except ValueError:
            threads = ""
        rss_kib = smaps.get("Rss")
        if rss_kib is None:
            rss_kib = int(status["VmRSS"].split()[0]) if status.get("VmRSS", "").split() else ""
        private_clean = smaps.get("Private_Clean", "")
        private_dirty = smaps.get("Private_Dirty", "")
        private = (private_clean + private_dirty
                   if isinstance(private_clean, int) and isinstance(private_dirty, int) else "")
        result.append({
            "pid": pid, "ppid": ppid, "comm": comm, "cpu_ticks": ticks,
            "kind": classify(pid, root_pid, comm, args, process_types.get(pid, "")),
            "rss_kib": rss_kib, "pss_kib": smaps.get("Pss", ""),
            "pss_anon_kib": smaps.get("Pss_Anon", ""),
            "pss_file_kib": smaps.get("Pss_File", ""),
            "pss_shmem_kib": smaps.get("Pss_Shmem", ""),
            "private_clean_kib": private_clean, "private_dirty_kib": private_dirty,
            "private_kib": private, "shared_clean_kib": smaps.get("Shared_Clean", ""),
            "shared_dirty_kib": smaps.get("Shared_Dirty", ""),
            "anonymous_kib": smaps.get("Anonymous", ""), "swap_kib": smaps.get("Swap", ""),
            "threads": threads, "cpu_percent_one_core": cpu_percent,
        })

    return result, {int(item["pid"]): (int(item["cpu_ticks"]), now)
                   for item in result if isinstance(item.get("pid"), int)}


def wait_for_ui(profile: Path, process: subprocess.Popen[bytes], timeout: int = 60) -> int:
    deadline = time.monotonic() + timeout
    active_port = profile / "DevToolsActivePort"
    last_error = "DevToolsActivePort not created"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"AppImage exited during startup with status {process.returncode}")
        try:
            port = int(active_port.read_text().splitlines()[0])
            request = urllib.request.Request(f"http://127.0.0.1:{port}/json/list")
            with urllib.request.urlopen(request, timeout=2) as response:
                targets = json.load(response)
            if any(item.get("type") == "page" and "27232" in item.get("url", "") for item in targets):
                return port
            last_error = "CDP is up; Aria page is not ready"
        except (OSError, ValueError, IndexError, json.JSONDecodeError) as error:
            last_error = str(error)
        time.sleep(0.25)
    raise TimeoutError(f"Aria UI did not become interactive within {timeout}s: {last_error}")


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def summarize(samples: list[dict[str, object]], duration_seconds: int) -> dict[str, object]:
    def metrics(values: list[float]) -> dict[str, float | None]:
        return {"median": percentile(values, 0.50), "p95": percentile(values, 0.95),
                "peak": max(values) if values else None}
    totals = {"pss_kib": [], "private_kib": [], "cpu_percent_one_core": []}
    by_kind: dict[str, list[float]] = {}
    for sample in samples:
        for key in totals:
            value = sample.get(key)
            if isinstance(value, (int, float)):
                totals[key].append(float(value))
        for kind, value in sample.get("by_kind_pss_kib", {}).items():
            if isinstance(value, (int, float)):
                by_kind.setdefault(kind, []).append(float(value))
    return {
        "sample_count": len(samples), "duration_seconds_requested": duration_seconds,
        "pss_kib": metrics(totals["pss_kib"]),
        "private_kib": metrics(totals["private_kib"]),
        "cpu_percent_one_core": metrics(totals["cpu_percent_one_core"]),
        "pss_by_process_kind_kib": {kind: metrics(values) for kind, values in sorted(by_kind.items())},
        "rss_tree_total": "intentionally omitted; RSS is not additive due to shared mappings",
        "gpu_memory": "not measured by /proc sampler",
        "js_heap": "not measured by /proc sampler; requires CDP Runtime/Performance sampling",
    }


def main() -> int:
    raise SystemExit('BLOCKED: legacy host-session GUI sampling is disabled pending independently verified OS isolation.')
    args = parse_args()
    artifact = args.artifact.resolve(strict=True)
    if not artifact.is_file() or not os.access(artifact, os.X_OK):
        raise SystemExit("artifact must be an executable AppImage")
    actual_sha = sha256_file(artifact)
    expected_sha = args.sha256.lower()
    if actual_sha != expected_sha:
        raise SystemExit(f"artifact SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")
    node_binary = args.node_binary.resolve(strict=True)
    cdp_sampler = args.cdp_sampler.resolve(strict=True)
    if not os.access(node_binary, os.X_OK) or not cdp_sampler.is_file():
        raise SystemExit("Executable Node runtime and CDP sampler script are required.")
    if os.geteuid() == 0:
        raise SystemExit("Run this sampler as a regular user; do not use sudo/root.")
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise SystemExit("A real GUI session is required; headless launch is not accepted as WSLg GUI evidence.")
    if platform.machine() != "x86_64":
        raise SystemExit(f"Expected x86_64 Linux, got {platform.machine()}")

    for port in (27232, 51230):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise SystemExit(f"Aria fixed port {port} is already in use; no existing process was touched.")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    scratch = Path(tempfile.mkdtemp(prefix="aria-phase6-memory-", dir="/tmp"))
    profile = scratch / "profile"
    for directory in [profile, scratch / "home", scratch / "tmp", *(scratch / name for name in ("xdg-config", "xdg-cache", "xdg-data"))]:
        directory.mkdir(mode=0o700)
    log_path = output / "application.log"
    metadata_path = output / "run.json"
    metadata: dict[str, object] = {
        "scenario": args.scenario, "artifact": artifact.name, "artifact_sha256": actual_sha,
        "environment": "WSLg" if "microsoft" in platform.release().lower() else "Linux GUI session",
        "kernel": platform.release(), "architecture": platform.machine(),
        "display_session": "Wayland" if os.environ.get("WAYLAND_DISPLAY") else "X11/WSLg display",
        "sample_interval_seconds": args.interval_seconds,
        "warmup_seconds": args.warmup_seconds,
        "duration_seconds_requested": args.duration_seconds,
        "units": {"proc_memory": "KiB", "budget": "decimal MB; 200 MB = 200,000,000 bytes"},
        "launch_mode": "standard AppImage; no extract-and-run, no --no-sandbox, no GPU-disabling switches",
        "gpu_memory_kib": None, "js_heap_used_kib": None,
        "node_api_memory_scope": "Node API runs in Electron Main; its CPU/PSS is included there, not a standalone process (per src/electron/services.js)",
        "application_user_data_path_contained": False,
        "os_isolation_verified": False,
        "scratch_profile_retained_on_failure": str(scratch),
    }
    environment = isolated_environment(scratch, dict(os.environ))
    inspector_port = allocate_loopback_port()
    inspector_port = allocate_loopback_port()
    command = [str(artifact), f"--user-data-dir={profile}", "--remote-debugging-port=0",
               f"--inspect=127.0.0.1:{inspector_port}", "--enable-logging=stderr"]
    command = [str(artifact), f"--user-data-dir={profile}", "--remote-debugging-port=0", "--enable-logging=stderr"]
    samples: list[dict[str, object]] = []
    previous: dict[int, tuple[int, float]] = {}
    process: subprocess.Popen[bytes] | None = None
    node_process: subprocess.Popen[bytes] | None = None
    node_log_stream = None
    process_info_path = output / "electron-process-info.json"
    failure: str | None = None
    with log_path.open("wb") as log:
        try:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.STDOUT, env=environment, start_new_session=True)
            metadata["launcher_pid"] = process.pid
            port = wait_for_ui(profile, process)
            metadata["cdp_loopback_port"] = port
            wait_for_main_inspector(inspector_port, process)
            ticks_per_second = os.sysconf("SC_CLK_TCK")
            node_log_stream = (output / "cdp-sampler.log").open("wb")
            node_process = subprocess.Popen(
                [str(node_binary), str(cdp_sampler), str(profile), str(scratch), str(output), args.scenario,
                 actual_sha, str(args.duration_seconds), str(args.interval_seconds), str(inspector_port)],
                stdout=node_log_stream, stderr=subprocess.STDOUT, start_new_session=True,
            )
            isolation_deadline = time.monotonic() + 20
            isolation_path = output / "isolation.json"
            while not isolation_path.exists():
                if node_process.poll() is not None or process.poll() is not None:
                    raise RuntimeError("Isolation verification failed before renderer access")
                if time.monotonic() >= isolation_deadline:
                    raise RuntimeError("Electron userData isolation could not be independently verified")
                time.sleep(0.05)
            isolation = json.loads(isolation_path.read_text(encoding="utf-8"))
            if isolation.get("status") != "PASS" or isolation.get("user_data_path_under_scratch") is not True:
                raise RuntimeError("Electron userData resolved outside the isolated scratch root")
            metadata["application_user_data_path_contained"] = True
            time.sleep(args.warmup_seconds)
            if process.poll() is not None:
                raise RuntimeError(f"AppImage exited during warmup with status {process.returncode}")
            start_sample = time.monotonic()
            (output / "sampling-started").touch(exist_ok=False)
            end_sample = start_sample + args.duration_seconds
            while time.monotonic() < end_sample:
                if process.poll() is not None:
                    raise RuntimeError(f"AppImage exited during sampling with status {process.returncode}")
                tick = time.monotonic()
                rows, current = process_tree(process.pid, previous, tick, ticks_per_second, read_process_types(process_info_path))
                if node_process.poll() is not None and node_process.returncode != 0:
                    raise RuntimeError(f"CDP sampler exited during measurement with status {node_process.returncode}")
                if not any(int(row["pid"]) == process.pid for row in rows):
                    raise RuntimeError("AppImage root process disappeared from /proc process tree")
                previous = current
                timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
                pss_values = [int(row["pss_kib"]) for row in rows if isinstance(row.get("pss_kib"), int)]
                private_values = [int(row["private_kib"]) for row in rows if isinstance(row.get("private_kib"), int)]
                cpu_values = [float(row["cpu_percent_one_core"]) for row in rows
                              if isinstance(row.get("cpu_percent_one_core"), (int, float))]
                by_kind: dict[str, int] = {}
                for row in rows:
                    if isinstance(row.get("pss_kib"), int):
                        kind = str(row["kind"])
                        by_kind[kind] = by_kind.get(kind, 0) + int(row["pss_kib"])
                sample = {
                    "pss_kib": sum(pss_values) if len(pss_values) == len(rows) and rows else None,
                    "private_kib": sum(private_values) if len(private_values) == len(rows) and rows else None,
                    "cpu_percent_one_core": sum(cpu_values) if cpu_values else None,
                    "by_kind_pss_kib": by_kind,
                }
                samples.append(sample)
                elapsed_ms = int((tick - start_sample) * 1000)
                with (output / "memory.csv").open("a", newline="", encoding="utf-8") as stream:
                    writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
                    if stream.tell() == 0:
                        writer.writeheader()
                    for row in rows:
                        writer.writerow({
                            "timestamp_utc": timestamp, "elapsed_ms": elapsed_ms,
                            "scenario": args.scenario, "artifact_sha256": actual_sha,
                            "scope": "process", "pid": row["pid"], "ppid": row["ppid"],
                            "process_kind": row["kind"], "comm": row["comm"],
                            **{key: row.get(key, "") for key in CSV_FIELDS[9:23]},
                            "pss_unreadable_processes": "", "gpu_memory_kib": "", "js_heap_used_kib": "",
                        })
                    writer.writerow({
                        "timestamp_utc": timestamp, "elapsed_ms": elapsed_ms,
                        "scenario": args.scenario, "artifact_sha256": actual_sha,
                        "scope": "tree-total", "pid": process.pid, "ppid": "",
                        "process_kind": "tree-total", "comm": "", "rss_kib": "",
                        "pss_kib": sample["pss_kib"], "private_kib": sample["private_kib"],
                        "cpu_percent_one_core": sample["cpu_percent_one_core"],
                        "pss_unreadable_processes": len(rows) - len(pss_values),
                        "gpu_memory_kib": "", "js_heap_used_kib": "",
                    })
                remaining = args.interval_seconds - (time.monotonic() - tick)
                if remaining > 0:
                    time.sleep(remaining)
            metadata["actual_sample_duration_seconds"] = round(time.monotonic() - start_sample, 3)
            if node_process is not None:
                try:
                    cdp_exit = node_process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    node_process.terminate()
                    cdp_exit = node_process.wait(timeout=5)
                metadata["cdp_sampler_exit_code"] = cdp_exit
                if cdp_exit != 0:
                    failure = failure or f"CDP process/memory sampler exited with status {cdp_exit}"
                try:
                    metadata["cdp_summary"] = json.loads((output / "cdp-summary.json").read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    metadata["cdp_summary"] = "missing or invalid; see cdp-sampler.log"
            metadata["summary"] = summarize(samples, args.duration_seconds)
        except BaseException as error:
            failure = f"{type(error).__name__}: {error}"
            metadata["failure"] = failure
        finally:
            if node_process is not None and node_process.poll() is None:
                node_process.terminate()
                try:
                    node_process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    node_process.kill()
                    node_process.wait(timeout=5)
            if process is not None:
                isolated = metadata.get("application_user_data_path_contained") is True
                remaining = wait_for_session_exit(process, 10) if isolated and not failure else live_session_pids(process.pid)
                if isolated and remaining and process.poll() is None:
                    metadata["shutdown_signal"] = "SIGTERM to isolated application leader"
                    process.terminate()
                    remaining = wait_for_session_exit(process, 10)
                cleanup_signals = (signal.SIGTERM, signal.SIGKILL) if isolated else (signal.SIGKILL,)
                for sig in cleanup_signals:
                    if not remaining:
                        break
                    metadata["forced_child_cleanup"] = sig.name
                    for pid in remaining:
                        stat = read_stat(Path("/proc") / str(pid) / "stat")
                        if stat is None or stat[3] != process.pid or stat[2] in {"Z", "X"}:
                            continue
                        try:
                            os.kill(pid, sig)
                        except ProcessLookupError:
                            pass
                    remaining = wait_for_session_exit(process, 5)
                metadata["process_group_terminated"] = not remaining
                metadata["live_session_pids_after_cleanup"] = remaining
                if not failure and (not isolated or process.returncode != 0 or "shutdown_signal" in metadata
                                    or "forced_child_cleanup" in metadata):
                    failure = f"AppImage did not exit cleanly after application userData path containment: {process.returncode}"
            metadata["process_exit_code_after_sampler_shutdown"] = process.returncode if process else None
            if node_log_stream is not None:
                node_log_stream.close()
            if metadata.get("process_group_terminated") is False:
                failure = failure or "AppImage child process group remained after cleanup timeout"
            if failure:
                metadata["failure"] = failure
            else:
                metadata["status"] = "PASS"
            metadata["measurement_note"] = (
                "PSS is summed across the sampled process tree. RSS is recorded per PID only; no tree RSS sum is reported. "
                "Process roles and JS heap are sampled separately over CDP; direct GPU memory is not available from /proc."
            )
            metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    if failure is None:
        # Scratch is created exclusively by this run and contains only its isolated, unauthenticated profile.
        shutil.rmtree(scratch)
        return 0
    print(f"Benchmark failed; logs and partial samples retained in {output}; isolated profile retained in {scratch}: {failure}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
