#!/usr/bin/env python3
"""Aggregate verified, repeated Phase 5 AppImage WSLg baseline runs."""
from __future__ import annotations

import csv
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BENCH = ROOT / "release/phase6/benchmarks"
REPORTS = ROOT / "release/phase6/reports"
EXPECTED_SHA = "313eb738b28a2db8805e6f34028b2da1133b01d2f7e5d3aa07c2021da53cc431"
RUNS = [BENCH / f"p5r3-home-wslg-repeat-{index:02d}" for index in range(1, 4)]


def stats(values: list[float]) -> tuple[float, float, float]:
    ordered = sorted(values)
    p95 = ordered[max(0, __import__("math").ceil(len(ordered) * 0.95) - 1)]
    return statistics.median(ordered), p95, max(ordered)


def mb(kib: float) -> str:
    return f"{kib * 1024 / 1_000_000:,.1f} MB ({kib / 1024:,.1f} MiB)"


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    runs = []
    for directory in RUNS:
        metadata_path = directory / "run.json"
        if not metadata_path.is_file():
            raise SystemExit(f"Missing run metadata: {metadata_path}")
        run = json.loads(metadata_path.read_text(encoding="utf-8"))
        summary = run.get("summary", {})
        if run.get("status") != "PASS" or run.get("artifact_sha256") != EXPECTED_SHA:
            raise SystemExit(f"Run failed validation: {directory}")
        if summary.get("sample_count", 0) < 170 or run.get("actual_sample_duration_seconds", 0) < 175:
            raise SystemExit(f"Run shorter than 175 seconds: {directory}")
        runs.append((directory, run))

    memory_rows, cpu_rows = [], []
    medians, p95s, peaks, cpu_medians, cpu_p95s, js_heaps = [], [], [], [], [], []
    roles: dict[str, list[float]] = {}
    startup_ms: list[tuple[str, int]] = []
    for directory, run in runs:
        summary = run["summary"]
        medians.append(float(summary["pss_kib"]["median"]))
        p95s.append(float(summary["pss_kib"]["p95"]))
        peaks.append(float(summary["pss_kib"]["peak"]))
        cpu_medians.append(float(summary["cpu_percent_one_core"]["median"]))
        cpu_p95s.append(float(summary["cpu_percent_one_core"]["p95"]))
        for kind, values in summary["pss_by_process_kind_kib"].items():
            roles.setdefault(kind, []).append(float(values["median"]))
        with (directory / "cdp-memory.csv").open(encoding="utf-8", newline="") as stream:
            cdp_rows = list(csv.DictReader(stream))
        heap_values = [float(row["js_heap_used_bytes"]) / 1024 for row in cdp_rows
                       if row["scope"] == "renderer-target" and row.get("js_heap_used_bytes")]
        if heap_values:
            js_heaps.extend(heap_values)
        for row in cdp_rows:
            row["run_id"] = directory.name
            if row["scope"] == "electron-process":
                cpu_rows.append(row)
        with (directory / "memory.csv").open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                row["run_id"] = directory.name
                memory_rows.append(row)
        log = (directory / "application.log").read_text(encoding="utf-8", errors="replace")
        match = re.search(r"startup first-frame:\s*(\d+)ms", log)
        if match:
            startup_ms.append((directory.name, int(match.group(1))))

    pooled_pss = [float(row["pss_kib"]) for row in memory_rows
                  if row.get("scope") == "tree-total" and row.get("pss_kib")]
    pooled_cpu = [float(row["cpu_percent_one_core"]) for row in memory_rows
                  if row.get("scope") == "tree-total" and row.get("cpu_percent_one_core")]
    pooled_median, pooled_p95, pooled_peak = stats(pooled_pss)
    cpu_median, cpu_p95, cpu_peak = stats(pooled_cpu)
    budget_kib = 200_000_000 / 1024
    environment = runs[0][1]
    lines = [
        "# Phase 6 Performance Report — Phase 5 r3 WSLg Baseline", "",
        "## Status", "",
        "**Baseline measured; optimization not yet attempted. Performance budgets FAIL in this WSLg idle-home scenario.** This is not a release performance verdict for native Ubuntu; it is a repeatable diagnostic baseline for the unchanged Phase 5 AppImage.", "",
        "## Method and scope", "",
        f"- Artifact: `release/phase5/linux/Aria-0.4.10-linux-x86_64.AppImage`, SHA-256 `{EXPECTED_SHA}` (checked by every run).",
        f"- Environment: `{environment.get('environment')}`, kernel `{environment.get('kernel')}`, display `{environment.get('display_session')}`. WSLg is not native Linux desktop evidence.",
        "- Scenario: unauthenticated guest profile, 1440×900 UI, Home page; standard FUSE AppImage launch, real GPU/sandbox path, no --no-sandbox, no forced GC. Each run warms up 45 s, then samples 180 s at one-second intervals. Three independent profiles; 540 seconds measured total.",
        "- Memory: sum of per-process `/proc/<pid>/smaps_rollup` PSS within the isolated app session; PSS avoids additive RSS/shared-mapping overcount. RSS remains per-process only. Private memory is Clean+Dirty; units are KiB. CPU is summed process CPU ticks as percent of one logical core. Node API is in Electron Main, not a separate PID.",
        "- CDP records Electron process types and cumulative CPU time plus renderer JS heap/DOM counters. GPU dedicated memory is not exposed by this setup and remains unmeasured.", "",
        "## Measured results", "",
        "| Run | PSS median | PSS P95 | PSS peak | CPU median (% single core) | CPU P95 | Startup first-frame marker |", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (directory, run), median, p95, peak, cm, cp in zip(runs, medians, p95s, peaks, cpu_medians, cpu_p95s):
        start = next((value for name, value in startup_ms if name == directory.name), None)
        lines.append(f"| {directory.name} | {mb(median)} | {mb(p95)} | {mb(peak)} | {cm:.2f}% | {cp:.2f}% | {str(start)+' ms (process uptime marker)' if start else 'not recorded'} |")
    lines += [
        f"| Pooled samples ({len(pooled_pss)} one-second samples) | {mb(pooled_median)} | {mb(pooled_p95)} | {mb(pooled_peak)} | {cpu_median:.2f}% | {cpu_p95:.2f}% | — |", "",
        f"- Foreground memory budget: 200 decimal MB = {budget_kib:,.0f} KiB. Pooled median is **{pooled_median / budget_kib:.2f}× the budget**; FAIL.",
        "- Background playback budget (150 MB) was not tested in this scenario; NOT RUN.",
        f"- CPU idle budget: 1% single core. Pooled median {cpu_median:.2f}%, P95 {cpu_p95:.2f}%; FAIL for this idle-home scenario.",
        f"- Renderer JS heap: pooled median/P95/peak {mb(stats(js_heaps)[0])} / {mb(stats(js_heaps)[1])} / {mb(stats(js_heaps)[2])} (converted from KiB of JS heap only; not total renderer/native memory).",
        "- 60 FPS, Balanced 30 FPS, GPU memory, foreground startup ≤1.5 s, minimized, playing, logged-in, large library and long-term growth: NOT RUN.", "",
        "## Phase 5 comparison", "",
        "Phase 5 reported one-off WSLg home snapshots of 461.1–475.4 MiB. Those were not repeated, time-windowed steady-state samples, and their exact profile/collection timing is not matched here. The current run is therefore not a controlled before/after comparison; the numerical difference must not be called a regression or optimization effect.", "",
        "## Next diagnostic", "",
        "The renderer and Chromium GPU process account for the largest individual PSS groups; this is a composition observation, not a root-cause finding. Renderer JS heap is small relative to renderer PSS, so native Chromium memory, decoded/image surfaces, mappings, and compositing remain candidates. No production-code optimization is claimed. Capture a separate CDP CPU profile and native/GPU telemetry, then compare identical guest-home, logged-in, playback, minimized, Eco/Balanced/High, and cache/library scenarios before changing implementation.", "",
        "## Evidence", "",
        "- Per-run `run.json`, `memory.csv`, `cdp-memory.csv`, `electron-process-info.json`, logs and screenshot are under the three run directories. `memory-wslg-baseline.csv` and `cpu-wslg-baseline.csv` are reproducible aggregate exports.",
        "- GPU memory is unmeasured; no GPU budget result is implied. No Phase 5 artifact or evidence was overwritten.", "",
    ]
    (REPORTS / "PERFORMANCE_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    role_stats = []
    for role, values in sorted(roles.items()):
        median, p95, peak = stats(values)
        role_stats.append((role, median, p95, peak))
    memory = [
        "# Phase 6 Memory Analysis — Repeated WSLg Baseline", "",
        "All values below derive from three 180-second runs of the byte-verified Phase 5 AppImage. Process PSS is additive within a single sample; RSS is deliberately not summed.", "",
        "| Process kind (CDP + /proc mapping) | Median PSS across run medians | P95 across run medians | Highest run median |", "|---|---:|---:|---:|",
    ]
    for role, median, p95, peak in role_stats:
        memory.append(f"| {role} | {mb(median)} | {mb(p95)} | {mb(peak)} |")
    memory += [
        "", "## Interpretation", "",
        "- Electron Main includes Node API execution and backend orchestration. Python is a separate embedded runtime process. No service was stopped or excluded to lower the total.",
        "- Renderer JS heap alone does not represent DOM/native/image/GPU allocations; DOM nodes, documents, frames and listener counts are recorded in CDP CSV.",
        "- Chromium GPU process PSS is not dedicated GPU VRAM. GPU memory remains NOT MEASURED.",
        "- These are foreground, visible-window, guest-home WSLg samples; there are no samples here for login, playback, caching, quality modes, minimize, or native sessions.",
        "- Native Linux baseline and optimization before/after measurements remain NOT RUN. No mitigation has been made based on this diagnostic-only measurement.", "",
    ]
    (REPORTS / "MEMORY_ANALYSIS.md").write_text("\n".join(memory), encoding="utf-8")

    with (BENCH / "memory-wslg-baseline.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(memory_rows[0].keys()))
        writer.writeheader()
        writer.writerows(memory_rows)
    grouped: dict[tuple[str, int], list[dict[str, str]]] = {}
    for row in cpu_rows:
        grouped.setdefault((row["run_id"], int(row["process_id"])), []).append(row)
    output_cpu = []
    for rows in grouped.values():
        rows.sort(key=lambda item: int(item["elapsed_ms"]))
        previous = None
        for row in rows:
            current = (int(row["elapsed_ms"]), float(row["cpu_time_seconds"]))
            if previous and current[0] > previous[0] and current[1] >= previous[1]:
                output_cpu.append({
                    "run_id": row["run_id"], "timestamp_utc": row["timestamp_utc"],
                    "scenario": row["scenario"], "artifact_sha256": row["artifact_sha256"],
                    "pid": row["process_id"], "process_type": row["process_type"],
                    "cpu_percent_one_core": round((current[1]-previous[1])/(current[0]-previous[0])*100_000, 4),
                    "cpu_time_seconds_total": current[1],
                })
            previous = current
    with (BENCH / "cpu-wslg-baseline.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ["run_id", "timestamp_utc", "scenario", "artifact_sha256", "pid", "process_type", "cpu_percent_one_core", "cpu_time_seconds_total"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output_cpu)
    print(f"Aggregated {len(runs)} verified runs; PSS pooled median={mb(pooled_median)}, CPU pooled median={cpu_median:.2f}%")


if __name__ == "__main__":
    main()
