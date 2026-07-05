"""Project acceptance runner for desktop login, parse, download, and performance checks."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
REPORT_DIR = ROOT / "runtime" / "reports"
HIGH_QUALITY_LEVELS = {"exhigh", "lossless", "hires", "sky", "jyeffect", "jymaster", "dolby"}


def redact_sensitive_text(text: Any) -> str:
    """Remove Cookie values and remote URLs before persisting command output."""
    value = "" if text is None else str(text)
    for key in ("MUSIC_U", "__csrf", "NMTID"):
        value = re.sub(rf"(?i)({re.escape(key)}=)[^;\s\"'&]+", rf"\1<redacted>", value)
    value = re.sub(r"https?://[^\s\"'<>]+", "<url_redacted>", value)
    return value


def command_text(command: List[str]) -> str:
    redacted: List[str] = []
    hide_next = False
    for item in command:
        if hide_next:
            redacted.append("<redacted>")
            hide_next = False
            continue
        redacted.append(item)
        if item == "--cookie":
            hide_next = True
    return redact_sensitive_text(" ".join(redacted))


def run_command(name: str, command: List[str], timeout: int) -> Dict[str, Any]:
    started_at = time.time()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {
            "name": name,
            "command": command_text(command),
            "success": completed.returncode == 0,
            "return_code": completed.returncode,
            "duration_seconds": round(time.time() - started_at, 2),
            "stdout_tail": redact_sensitive_text(completed.stdout[-4000:]),
            "stderr_tail": redact_sensitive_text(completed.stderr[-4000:]),
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "name": name,
            "command": command_text(command),
            "success": False,
            "return_code": None,
            "duration_seconds": round(time.time() - started_at, 2),
            "error": f"timed out after {timeout} seconds",
            "stdout_tail": redact_sensitive_text((exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else ""),
            "stderr_tail": redact_sensitive_text((exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else ""),
        }


def read_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"success": False, "error": f"could not read JSON report: {exc}"}


def dist_metrics() -> Dict[str, Any]:
    dist_dir = ROOT / "dist" / "win-unpacked"
    if not dist_dir.exists():
        return {"exists": False, "file_count": 0, "bytes": 0}
    files = [path for path in dist_dir.rglob("*") if path.is_file()]
    total = sum(path.stat().st_size for path in files)
    return {
        "exists": True,
        "file_count": len(files),
        "bytes": total,
        "megabytes": round(total / 1024 / 1024, 2),
    }


def default_report_path() -> Path:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    return REPORT_DIR / f"v1_{timestamp}_acceptance_report.json"


def check_success(checks: List[Dict[str, Any]], name: str) -> bool:
    return any(check.get("name") == name and check.get("success") for check in checks)


def effective_parse_result(self_check: Dict[str, Any]) -> Dict[str, Any]:
    result = self_check.get("effective_parse") or self_check.get("parse") or {}
    return result if isinstance(result, dict) else {}


def build_summary(
    qr_login_requested: bool,
    self_check: Dict[str, Any],
    checks: List[Dict[str, Any]],
    browser_login_requested: bool = False,
) -> Dict[str, Any]:
    parse_result = effective_parse_result(self_check)
    requested_level = str(parse_result.get("requested_level") or "").lower()
    api_level = str(parse_result.get("api_level") or "").lower()
    cookie_before = self_check.get("cookie_before", {})
    cookie_after = self_check.get("cookie_after", {})
    cookie_used = parse_result.get("cookie_used", {})
    account_probe = self_check.get("account_probe", {})
    account_confirmed = bool(account_probe.get("logged_in"))
    qr_login_proven = bool(
        qr_login_requested
        and self_check.get("qr_login", {}).get("success")
        and account_confirmed
        and cookie_after.get("usable_for_member", cookie_after.get("has_music_u"))
        and cookie_used.get("usable_for_member", cookie_used.get("has_music_u"))
    )
    browser_login_proven = bool(
        browser_login_requested
        and self_check.get("browser_login", {}).get("success")
        and account_confirmed
        and cookie_after.get("usable_for_member", cookie_after.get("has_music_u"))
        and cookie_used.get("usable_for_member", cookie_used.get("has_music_u"))
    )
    existing_cookie_proven = bool(
        not qr_login_requested
        and not browser_login_requested
        and account_confirmed
        and cookie_before.get("usable_for_member", cookie_before.get("has_music_u"))
        and cookie_used.get("usable_for_member", cookie_used.get("has_music_u"))
    )
    login_proven = qr_login_proven or browser_login_proven or existing_cookie_proven
    parse_proven = bool(parse_result.get("success"))
    if requested_level in HIGH_QUALITY_LEVELS:
        parse_proven = parse_proven and bool(parse_result.get("quality_satisfied"))
    high_quality_proven = bool(
        parse_proven
        and login_proven
        and requested_level in HIGH_QUALITY_LEVELS
        and api_level in HIGH_QUALITY_LEVELS
        and parse_result.get("quality_satisfied")
    )
    download_proven = bool(self_check.get("download", {}).get("success"))
    player_proven = check_success(checks, "frontend_logic")
    ui_quality_proven = check_success(checks, "ui_quality")
    documentation_proven = check_success(checks, "documentation")
    packaging_proven = check_success(checks, "electron_packaging") and (
        check_success(checks, "electron_dist_dir") or check_success(checks, "packaged_python_imports")
    )
    performance_proven = check_success(checks, "performance_budget")
    all_checks_passed = all(check.get("success") for check in checks)

    summary = {
        "all_checks_passed": all_checks_passed,
        "login_proven": login_proven,
        "qr_login_proven": qr_login_proven,
        "browser_login_proven": browser_login_proven,
        "existing_cookie_proven": existing_cookie_proven,
        "parse_proven": parse_proven,
        "high_quality_proven": high_quality_proven,
        "download_proven": download_proven,
        "player_proven": player_proven,
        "ui_quality_proven": ui_quality_proven,
        "documentation_proven": documentation_proven,
        "packaging_proven": packaging_proven,
        "performance_proven": performance_proven,
        "complete": all_checks_passed
        and login_proven
        and parse_proven
        and high_quality_proven
        and download_proven
        and player_proven
        and ui_quality_proven
        and documentation_proven
        and packaging_proven
        and performance_proven,
    }

    blockers = []
    if not login_proven:
        if cookie_before.get("placeholder_cookie") or cookie_used.get("placeholder_cookie"):
            blockers.append(
                "Real NetEase login is not proven because the current cookie is a test placeholder. "
                "Clear it, then scan a real member account or save a real MUSIC_U cookie."
            )
        elif account_probe and not account_confirmed:
            blockers.append(
                "Real NetEase login is not proven because NetEase did not confirm the account profile. "
                "Rerun with --browser-login, rerun with --qr-login, or refresh and save a real MUSIC_U cookie."
            )
        else:
            blockers.append(
                "Real NetEase login is not proven. Rerun with --browser-login, rerun with --qr-login and scan "
                "with the NetEase Cloud Music app, or run it after the desktop app has saved a real member cookie."
            )
    if not parse_proven:
        if parse_result.get("success") and requested_level in HIGH_QUALITY_LEVELS and not parse_result.get("quality_satisfied"):
            blockers.append(
                f"NetEase parsing is not proven for requested quality {requested_level}: "
                f"actual api_level={api_level or '-'} and quality_satisfied=false."
            )
        else:
            blockers.append("NetEase parsing is not proven. Confirm the self-check parse result has success=true.")
    if not high_quality_proven:
        blockers.append(
            "Member high-quality parsing is not proven. Run acceptance with a non-standard level such as "
            "--level lossless, and confirm parse.quality_satisfied is true."
        )
    if not download_proven:
        blockers.append("Download is not proven. Confirm the self-check download result has success=true.")
    if not player_proven:
        blockers.append("Player behavior is not proven. The frontend_logic check must pass.")
    if not ui_quality_proven:
        blockers.append("UI quality is not proven. The ui_quality check must pass.")
    if not documentation_proven:
        blockers.append("Documentation is not proven. The documentation check must pass.")
    if not packaging_proven:
        blockers.append("Electron packaging is not proven. The electron packaging and packaged Python checks must pass.")
    if not performance_proven:
        blockers.append("Performance budget is not proven. The performance_budget check must pass.")
    failed_checks = [check.get("name", "unknown") for check in checks if not check.get("success")]
    if failed_checks:
        blockers.append(f"Failed checks: {', '.join(failed_checks)}")
    if blockers:
        summary["blockers"] = blockers
        summary["blocker"] = blockers[0]
    return summary


def build_diagnostics(self_check: Dict[str, Any], summary: Dict[str, Any], checks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Return machine-readable acceptance failure context without another network call."""
    parse_result = effective_parse_result(self_check)
    cookie_before = self_check.get("cookie_before", {})
    cookie_after = self_check.get("cookie_after", {})
    cookie_used = parse_result.get("cookie_used", {})
    download = self_check.get("download", {})
    network = self_check.get("network", {})
    account_probe = self_check.get("account_probe", {})
    active_cookie = cookie_used or cookie_after or cookie_before
    return {
        "network_reachable": bool(network.get("reachable")),
        "network_blocked": bool(network.get("network_blocked")),
        "account_probe_checked": bool(account_probe.get("checked")),
        "account_logged_in": bool(account_probe.get("logged_in")),
        "account_probe_error_code": account_probe.get("error_code") or "",
        "account_probe_message": account_probe.get("message") or "",
        "cookie_file": active_cookie.get("cookie_file") or cookie_before.get("cookie_file"),
        "cookie_configured": bool(active_cookie.get("configured")),
        "cookie_has_music_u": bool(active_cookie.get("has_music_u")),
        "cookie_usable_for_member": bool(active_cookie.get("usable_for_member", active_cookie.get("has_music_u"))),
        "placeholder_cookie": bool(active_cookie.get("placeholder_cookie")),
        "song_id": parse_result.get("song_id"),
        "requested_level": parse_result.get("requested_level"),
        "api_level": parse_result.get("api_level"),
        "quality_satisfied": bool(parse_result.get("quality_satisfied")),
        "quality_downgraded": bool(parse_result.get("quality_downgraded")),
        "url_present": bool(parse_result.get("url_present") or parse_result.get("url")),
        "download_success": bool(download.get("success")),
        "download_reason": download.get("reason") or download.get("error") or "",
        "failed_checks": [check.get("name", "unknown") for check in checks if not check.get("success")],
    }


def build_next_actions(summary: Dict[str, Any], diagnostics: Dict[str, Any]) -> List[str]:
    actions: List[str] = []
    song_id = str(diagnostics.get("song_id") or "33894312")
    requested_level = str(diagnostics.get("requested_level") or "lossless")
    if diagnostics.get("network_blocked"):
        actions.append("Python network access appears blocked. Allow Python network access, then rerun acceptance.")
    if not summary.get("login_proven"):
        if diagnostics.get("placeholder_cookie"):
            actions.append("Remove the placeholder cookie, then log in with a real NetEase member account.")
        elif diagnostics.get("account_probe_checked") and not diagnostics.get("account_logged_in"):
            actions.append(
                "NetEase did not confirm the current account Cookie. Rerun with --browser-login, "
                "rerun with --qr-login, or refresh and save a real MUSIC_U cookie."
            )
        else:
            actions.append("Rerun with --browser-login, rerun with --qr-login, or save a real MUSIC_U cookie in the desktop app first.")
    if diagnostics.get("quality_downgraded"):
        actions.append(
            f"The song returned {diagnostics.get('api_level') or '-'} instead of "
            f"{diagnostics.get('requested_level') or '-'}. Try a member track that supports the requested quality."
        )
        actions.append(
            ".\\.venv\\Scripts\\python.exe tools\\v2_20260622_lossless_candidate_scan.py "
            f"{song_id} 185668 33894312 --level {requested_level}"
        )
    if not summary.get("download_proven") and summary.get("high_quality_proven"):
        actions.append("The requested quality is satisfied, but download failed. Check download directory permissions, then save again.")
    if not actions and summary.get("blockers"):
        actions.append(str(summary["blockers"][0]))
    return actions


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run desktop acceptance checks.")
    parser.add_argument("--qr-login", action="store_true", help="Wait for real NetEase QR login during self-check")
    parser.add_argument("--qr-timeout", type=int, default=180, help="QR login timeout in seconds")
    parser.add_argument("--browser-login", action="store_true", help="Open a temporary browser for NetEase login during self-check")
    parser.add_argument("--browser-timeout", type=int, default=240, help="Browser login timeout in seconds")
    parser.add_argument("--browser-executable", help="Path to Chrome or Edge used for --browser-login")
    parser.add_argument("--browser-url", default="https://music.163.com/#/login", help="NetEase login URL opened for --browser-login")
    parser.add_argument("--song-id", default="33894312", help="Song ID used by parse/download self-check")
    parser.add_argument("--fallback-song-ids", default="185668,33894312", help="Comma/space separated fallback song IDs scanned if the primary song is downgraded")
    parser.add_argument("--level", default="lossless", help="Requested quality level")
    parser.add_argument("--cookie", help="Raw NetEase Cookie passed to parse_self_check.py for this run only")
    parser.add_argument("--cookie-file", help="Cookie file passed to parse_self_check.py for this run only")
    parser.add_argument("--skip-build", action="store_true", help="Skip npm run dist:dir")
    parser.add_argument("--output", help="Write acceptance JSON report to this path")
    return parser.parse_args()


def build_self_check_command(python: str, args: argparse.Namespace, self_check_report: Path) -> List[str]:
    command = [
        python,
        "tools/parse_self_check.py",
        "--song-id",
        str(args.song_id),
        "--level",
        args.level,
        "--download",
        "--probe-account",
        "--output",
        str(self_check_report),
    ]
    cookie = getattr(args, "cookie", None)
    cookie_file = getattr(args, "cookie_file", None)
    if cookie:
        command.extend(["--cookie", cookie])
    if cookie_file:
        command.extend(["--cookie-file", cookie_file])
    fallback_song_ids = getattr(args, "fallback_song_ids", "")
    if fallback_song_ids:
        command.extend(["--fallback-song-ids", str(fallback_song_ids)])
    if args.qr_login:
        command.extend(["--qr-login", "--qr-timeout", str(args.qr_timeout)])
    if getattr(args, "browser_login", False):
        command.extend(["--browser-login", "--browser-timeout", str(args.browser_timeout)])
        if getattr(args, "browser_executable", None):
            command.extend(["--browser-executable", args.browser_executable])
        if getattr(args, "browser_url", None):
            command.extend(["--browser-url", args.browser_url])
    return command


def main() -> int:
    args = parse_args()
    python = str(PYTHON if PYTHON.exists() else sys.executable)
    report_path = Path(args.output) if args.output else default_report_path()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    checks: List[Dict[str, Any]] = []
    checks.append(run_command(
        "python_compile",
        [python, "-m", "py_compile", "main.py", "music_api.py", "music_downloader.py", "tools/parse_self_check.py"],
        60,
    ))
    checks.append(run_command("python_unittest", [python, "-m", "unittest", "discover", "-s", "tests"], 180))
    checks.append(run_command("frontend_logic", ["node", "tests/frontend_logic_check.js"], 60))
    checks.append(run_command("ui_quality", ["npm.cmd", "run", "check:ui"], 60))
    checks.append(run_command("documentation", ["npm.cmd", "run", "check:docs"], 60))
    checks.append(run_command("electron_packaging", ["node", "tests/electron_packaging_check.js"], 60))

    if not args.skip_build:
        checks.append(run_command("electron_dist_dir", ["npm.cmd", "run", "dist:dir"], 240))

    checks.append(run_command("performance_budget", ["npm.cmd", "run", "check:performance"], 90))

    packaged_python = ROOT / "dist" / "win-unpacked" / "resources" / "app" / ".venv" / "Scripts" / "python.exe"
    if packaged_python.exists():
        checks.append(run_command(
            "packaged_python_imports",
            [
                str(packaged_python),
                "-c",
                "import flask, requests, qrcode, PIL, cryptography, aiohttp; import main; print('packaged python imports ok')",
            ],
            90,
        ))
    else:
        checks.append({
            "name": "packaged_python_imports",
            "success": False,
            "error": f"packaged Python was not found: {packaged_python}",
        })

    self_check_report = report_path.with_name(report_path.stem + "_self_check.json")
    self_check_cmd = build_self_check_command(python, args, self_check_report)
    login_timeout = max(args.qr_timeout if args.qr_login else 0, args.browser_timeout if args.browser_login else 0)
    checks.append(run_command("netease_parse_download_self_check", self_check_cmd, login_timeout + 180))

    self_check = read_json(self_check_report) if self_check_report.exists() else {}
    summary = build_summary(args.qr_login, self_check, checks, args.browser_login)
    diagnostics = build_diagnostics(self_check, summary, checks)
    next_actions = build_next_actions(summary, diagnostics)

    acceptance = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "objective": "Electron desktop app with NetEase login, parse, download, player, and low resource use",
        "summary": summary,
        "diagnostics": diagnostics,
        "next_actions": next_actions,
        "dist": dist_metrics(),
        "self_check_report": str(self_check_report.absolute()),
        "self_check": self_check,
        "checks": checks,
    }

    report_path.write_text(json.dumps(acceptance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(acceptance["summary"], ensure_ascii=False, indent=2))
    print(f"Acceptance report: {report_path}")
    return 0 if acceptance["summary"]["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
