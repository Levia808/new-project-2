"""End-to-end self check for NetEase login and parsing.

The checks are intentionally runnable from the project root after the Windows
firewall/security policy allows the local Python interpreter to reach NetEase.
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from music_api import (  # noqa: E402
    APIException,
    QRLoginManager,
    account_profile,
    get_cookie_file_path,
    get_cookie_write_file_path,
    is_placeholder_cookie,
    is_quality_downgraded,
    is_quality_satisfied,
    load_cookies,
    name_v1,
    normalize_quality_level,
    parse_cookie_string,
    url_v1,
)
from music_downloader import DownloadException, MusicDownloader, MusicInfo  # noqa: E402


def check_tcp(host: str, port: int = 443, timeout: float = 5.0) -> Dict[str, Any]:
    started_at = time.time()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
        return {
            "host": host,
            "port": port,
            "reachable": True,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": "",
        }
    except Exception as exc:
        return {
            "host": host,
            "port": port,
            "reachable": False,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": str(exc),
        }


def check_https(url: str, timeout: float = 8.0) -> Dict[str, Any]:
    started_at = time.time()
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"},
            timeout=timeout,
        )
        return {
            "url": url,
            "reachable": response.status_code < 500,
            "status_code": response.status_code,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": "",
        }
    except requests.RequestException as exc:
        return {
            "url": url,
            "reachable": False,
            "status_code": None,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": str(exc),
        }


def check_https_post(url: str, timeout: float = 8.0) -> Dict[str, Any]:
    started_at = time.time()
    try:
        response = requests.post(
            url,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://music.163.com/",
                "Origin": "https://music.163.com",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"params": "probe", "encSecKey": "probe"},
            timeout=timeout,
        )
        return {
            "url": url,
            "method": "POST",
            "reachable": response.status_code < 500,
            "status_code": response.status_code,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": "",
        }
    except requests.RequestException as exc:
        return {
            "url": url,
            "method": "POST",
            "reachable": False,
            "status_code": None,
            "latency_ms": round((time.time() - started_at) * 1000, 2),
            "error": str(exc),
        }


def check_network() -> Dict[str, Any]:
    probes = [
        check_tcp("music.163.com"),
        check_tcp("interface3.music.163.com"),
        check_tcp("m701.music.126.net"),
    ]
    http_probes = [
        check_https("https://music.163.com/"),
        check_https("https://interface3.music.163.com/api/v3/song/detail"),
    ]
    post_probes = [
        check_https_post("https://music.163.com/weapi/login/qrcode/unikey"),
        check_https_post("https://interface3.music.163.com/eapi/song/enhance/player/url/v1"),
    ]
    probe_errors = [item["error"] for item in [*probes, *http_probes, *post_probes]]
    blocked = any(
        "WinError 10013" in error
        or "访问权限不允许" in error
        or "以一种访问权限不允许的方式" in error
        for error in probe_errors
    )
    helper = ROOT / "tools" / "allow-python-outbound.ps1"
    return {
        "reachable": (
            all(item["reachable"] for item in probes[:2])
            and all(item["reachable"] for item in http_probes)
            and all(item["reachable"] for item in post_probes)
        ),
        "network_blocked": blocked,
        "python_executable": sys.executable,
        "firewall_helper": str(helper),
        "probes": probes,
        "http_probes": http_probes,
        "post_probes": post_probes,
        "remediation_steps": [
            f"Allow outbound HTTPS for this Python executable: {sys.executable}",
            f'From an elevated PowerShell window, run: powershell -NoProfile -ExecutionPolicy Bypass -File "{helper}"',
            "Restart the Flask service or rerun this command after changing firewall/security settings.",
            "Run again with --qr-login after network.reachable becomes true.",
        ] if blocked else [],
    }


def resolve_check_cookies(cookie: Optional[str] = None, cookie_file: Optional[str] = None) -> Dict[str, Any]:
    """Resolve self-check cookies without exposing raw cookie values."""
    if cookie:
        return {
            "cookies": parse_cookie_string(cookie),
            "source": "argument",
            "cookie_file": None,
        }
    if cookie_file:
        path = Path(cookie_file)
        return {
            "cookies": load_cookies(str(path)),
            "source": "file_argument",
            "cookie_file": path,
        }
    path = Path(get_cookie_file_path())
    return {
        "cookies": load_cookies(str(path)),
        "source": "file",
        "cookie_file": path,
    }


def cookie_status(cookie: Optional[str] = None, cookie_file: Optional[str] = None) -> Dict[str, Any]:
    resolved = resolve_check_cookies(cookie, cookie_file)
    return cookie_status_from_cookies(
        resolved["cookies"],
        resolved["cookie_file"],
        resolved["source"],
    )


def classify_account_probe_error(error: Exception) -> str:
    message = str(error)
    if any(marker in message for marker in ("WinError 10013", "Permission denied", "访问权限不允许", "以一种访问权限不允许的方式")):
        return "EXTERNAL_NETWORK_BLOCKED"
    if any(marker in message for marker in ("timed out", "Read timed out", "ConnectTimeout", "Timeout")):
        return "EXTERNAL_NETWORK_TIMEOUT"
    if any(marker in message for marker in ("NameResolutionError", "getaddrinfo failed", "nodename nor servname")):
        return "EXTERNAL_DNS_FAILED"
    return "NETEASE_ACCOUNT_UNCONFIRMED"


def account_probe(cookie: Optional[str] = None, cookie_file: Optional[str] = None) -> Dict[str, Any]:
    """Confirm whether NetEase accepts the resolved Cookie without exposing Cookie values."""
    resolved = resolve_check_cookies(cookie, cookie_file)
    status = cookie_status_from_cookies(
        resolved["cookies"],
        resolved["cookie_file"],
        resolved["source"],
    )
    probe: Dict[str, Any] = {
        "checked": False,
        "logged_in": False,
        "reachable": False,
        "profile": None,
        "error_code": "",
        "message": "",
        "cookie": status,
    }
    if not status["usable_for_member"]:
        probe["message"] = "resolved Cookie is missing a real MUSIC_U"
        return probe

    probe["checked"] = True
    try:
        profile = account_profile(resolved["cookies"])
    except APIException as exc:
        probe.update({
            "error_code": classify_account_probe_error(exc),
            "message": str(exc),
        })
        return probe

    probe.update({
        "logged_in": True,
        "reachable": True,
        "profile": {
            "userId": profile.get("userId"),
            "nickname": profile.get("nickname", ""),
            "avatarUrl": profile.get("avatarUrl", ""),
            "vipType": profile.get("vipType"),
        },
        "message": "NetEase account profile confirmed",
    })
    return probe


def cookie_status_from_cookies(
    cookies: Dict[str, str],
    cookie_file: Optional[Path] = None,
    source: str = "file",
) -> Dict[str, Any]:
    cookie_file = cookie_file or Path(get_cookie_file_path())
    has_music_u = bool(cookies.get("MUSIC_U"))
    placeholder_cookie = is_placeholder_cookie(cookies)
    return {
        "source": source,
        "argument_cookie_used": source == "argument",
        "cookie_file": str(cookie_file.absolute()),
        "configured": bool(cookies),
        "has_music_u": has_music_u,
        "placeholder_cookie": placeholder_cookie,
        "usable_for_member": has_music_u and not placeholder_cookie,
        "cookie_count": len(cookies),
        "present_keys": [key for key in ("MUSIC_U", "__csrf", "NMTID") if cookies.get(key)],
    }


def write_cookie(cookies: Dict[str, str]) -> None:
    if not cookies.get("MUSIC_U"):
        raise ValueError("login completed but MUSIC_U was not returned")
    if is_placeholder_cookie(cookies):
        raise ValueError("login returned a placeholder MUSIC_U; use a real NetEase member account")
    merged = dict(cookies)
    merged.setdefault("os", "pc")
    merged.setdefault("appver", "8.9.70")
    cookie_file = Path(get_cookie_write_file_path())
    cookie_file.parent.mkdir(parents=True, exist_ok=True)
    cookie_file.write_text("; ".join(f"{key}={value}" for key, value in merged.items()) + "\n", encoding="utf-8")


def default_qr_image_path() -> Path:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    return ROOT / "runtime" / "qr-login" / f"v1_{timestamp}_qr_login.png"


def write_qr_image(qr_url: str, output_path: Optional[str] = None) -> Dict[str, Any]:
    try:
        import qrcode

        path = Path(output_path) if output_path else default_qr_image_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        image = qrcode.make(qr_url)
        image.save(path)
        return {"success": True, "file_path": str(path.absolute())}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def qr_login(timeout: int, interval: int, qr_image_output: Optional[str] = None) -> Dict[str, Any]:
    manager = QRLoginManager()
    created = manager.create_qr_login()
    if not created.get("success"):
        return {"success": False, "stage": "create", "error": created.get("message", "unknown")}

    qr_image = write_qr_image(created["qr_url"], qr_image_output)
    print("Scan this URL with NetEase Cloud Music App:")
    print(created["qr_url"])
    if qr_image.get("success"):
        print(f"QR image file: {qr_image['file_path']}")
    print("")

    deadline = time.time() + timeout
    last_status: Dict[str, Any] = {}
    while time.time() < deadline:
        code, cookies = manager.check_qr_login(created["qr_key"], created.get("qr_provider", "eapi"))
        status = {
            800: "expired",
            801: "waiting",
            802: "scanned",
            803: "success",
        }.get(code, f"unknown:{code}")
        last_status = {"code": code, "status": status, "cookie_count": len(cookies), "has_music_u": bool(cookies.get("MUSIC_U"))}
        print(f"QR status: {status}")
        if code == 803:
            write_cookie(cookies)
            return {"success": True, "stage": "status", **last_status, "qr_image": qr_image, "cookie": cookie_status()}
        if code == 800:
            return {"success": False, "stage": "status", **last_status, "qr_image": qr_image}
        if interval > 0:
            time.sleep(interval)
    return {"success": False, "stage": "timeout", **last_status, "qr_image": qr_image}


def default_browser_login_report_path() -> Path:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    return ROOT / "runtime" / "reports" / f"v1_{timestamp}_browser_cookie_login_self_check.json"


def browser_login(
    timeout: int,
    browser_executable: Optional[str] = None,
    browser_url: str = "https://music.163.com/#/login",
) -> Dict[str, Any]:
    """Run the browser Cookie login helper as a subprocess to avoid import cycles."""
    report_path = default_browser_login_report_path()
    command = [
        sys.executable,
        str(ROOT / "tools" / "v1_20260623_auto_cookie_login.py"),
        "--browser-login",
        "--verify-account",
        "--browser-timeout",
        str(timeout),
        "--browser-url",
        browser_url,
        "--output",
        str(report_path),
    ]
    if browser_executable:
        command.extend(["--browser-executable", browser_executable])

    started_at = time.time()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(timeout + 45, 60),
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "success": False,
            "stage": "subprocess_timeout",
            "method": "browser_cookie",
            "duration_seconds": round(time.time() - started_at, 2),
            "error": f"browser login helper timed out after {timeout + 45} seconds",
            "stdout_tail": (exc.stdout or "")[-1000:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": (exc.stderr or "")[-1000:] if isinstance(exc.stderr, str) else "",
        }

    helper_report: Dict[str, Any] = {}
    if report_path.exists():
        try:
            helper_report = json.loads(report_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            helper_report = {"error": f"could not parse browser login report: {exc}"}

    return {
        "success": completed.returncode == 0,
        "stage": "helper",
        "method": "browser_cookie",
        "return_code": completed.returncode,
        "duration_seconds": round(time.time() - started_at, 2),
        "report": str(report_path.absolute()),
        "login": helper_report.get("login", {}),
        "cookie_after": helper_report.get("cookie_after", {}),
        "account_probe": helper_report.get("account_probe", {}),
        "stdout_tail": completed.stdout[-1000:],
        "stderr_tail": completed.stderr[-1000:],
    }


DEFAULT_PARSE_SONG_ID = 33894312


def parse_failure_diagnostics(detail: Dict[str, Any], url_payload: Dict[str, Any]) -> Dict[str, Any]:
    privilege = (detail.get("privileges") or [{}])[0]
    url_data = (url_payload.get("data") or [{}])[0]
    return {
        "url_code": url_data.get("code"),
        "url_message": url_data.get("message"),
        "url_level_confuse": url_data.get("levelConfuse"),
        "free_trial_cannot_listen_reason": (url_data.get("freeTrialPrivilege") or {}).get("cannotListenReason"),
        "privilege": {
            key: privilege.get(key)
            for key in (
                "st",
                "pl",
                "dl",
                "sp",
                "cp",
                "fl",
                "payed",
                "fee",
                "toast",
                "playMaxBrLevel",
                "downloadMaxBrLevel",
            )
        },
    }


def describe_parse_result(
    requested_level: str,
    api_level: Any,
    has_url: bool,
    quality_satisfied: bool,
    quality_downgraded: bool,
) -> Dict[str, str]:
    """Return user-facing parse status without exposing playable URLs."""
    if not has_url:
        return {
            "parse_status": "unresolved",
            "failure_summary": "NetEase did not return a playable URL",
        }
    if quality_satisfied:
        return {
            "parse_status": "satisfied",
            "failure_summary": "",
        }
    api_level_text = str(api_level or "unknown")
    if quality_downgraded:
        status = "downgraded"
    else:
        status = "mismatch"
    return {
        "parse_status": status,
        "failure_summary": f"actual api_level {api_level_text} does not satisfy requested {requested_level}",
    }


def check_parse(
    song_id: int,
    level: str,
    cookie: Optional[str] = None,
    cookie_file: Optional[str] = None,
) -> Dict[str, Any]:
    level = normalize_quality_level(level)
    resolved = resolve_check_cookies(cookie, cookie_file)
    cookies = resolved["cookies"]
    cookie_used = cookie_status_from_cookies(
        cookies,
        resolved["cookie_file"],
        resolved["source"],
    )
    if level != "standard" and not cookie_used["usable_for_member"]:
        return {
            "success": False,
            "parse_status": "missing_member_cookie",
            "failure_summary": "requested member quality requires a real MUSIC_U cookie",
            "error_code": "MEMBER_COOKIE_MISSING" if not cookie_used["has_music_u"] else "MEMBER_COOKIE_PLACEHOLDER",
            "error": "requested member quality requires a real MUSIC_U cookie",
            "song_id": song_id,
            "requested_level": level,
            "cookie_used": cookie_used,
        }
    try:
        detail = name_v1(song_id, cookies)
        url_payload = url_v1(song_id, level, cookies)
    except APIException as exc:
        return {"success": False, "error": str(exc)}

    song = (detail.get("songs") or [{}])[0]
    url_data = (url_payload.get("data") or [{}])[0]
    api_level = url_data.get("level")
    has_url = bool(url_data.get("url"))
    quality_satisfied = is_quality_satisfied(level, api_level) if has_url else False
    quality_downgraded = is_quality_downgraded(level, api_level) if has_url else False
    result = {
        "success": has_url,
        "song_id": song_id,
        "name": song.get("name", ""),
        "artist": "/".join(item.get("name", "") for item in song.get("ar", []) if item.get("name")),
        "album": (song.get("al") or {}).get("name", ""),
        "pic_url": (song.get("al") or {}).get("picUrl", ""),
        "duration": (song.get("dt") or 0) // 1000,
        "track_number": song.get("no", 0),
        "requested_level": level,
        "api_level": api_level,
        "quality_satisfied": quality_satisfied,
        "quality_downgraded": quality_downgraded,
        "type": url_data.get("type"),
        "size": url_data.get("size"),
        "bitrate": url_data.get("br"),
        "url_present": bool(url_data.get("url")),
        "url": url_data.get("url", ""),
        "cookie_used": cookie_used,
    }
    result.update(describe_parse_result(level, api_level, has_url, quality_satisfied, quality_downgraded))
    if not result["success"]:
        result["failure_diagnostics"] = parse_failure_diagnostics(detail, url_payload)
    return result


def check_download(parse_result: Dict[str, Any], level: str, download_dir: str) -> Dict[str, Any]:
    """Download the parsed audio URL and report the local file evidence."""
    if not parse_result.get("success") or not parse_result.get("url"):
        return {
            "success": False,
            "skipped": True,
            "reason": "parse did not return a playable URL",
        }

    try:
        song_id = int(parse_result["song_id"])
        music_info = MusicInfo(
            id=song_id,
            name=parse_result.get("name") or f"song-{song_id}",
            artists=parse_result.get("artist") or "unknown",
            album=parse_result.get("album") or "",
            pic_url=parse_result.get("pic_url") or "",
            duration=int(parse_result.get("duration") or 0),
            track_number=int(parse_result.get("track_number") or 0),
            download_url=parse_result["url"],
            file_type=(parse_result.get("type") or "mp3").lower(),
            file_size=int(parse_result.get("size") or 0),
            quality=parse_result.get("api_level") or level,
        )
        downloader = MusicDownloader(download_dir=download_dir)
        result = downloader.download_music_file(song_id, level, music_info=music_info)
        if not result.success:
            return {
                "success": False,
                "error": result.error_message or "download failed without detail",
            }

        if not result.file_path:
            return {"success": False, "error": "download succeeded without a file path"}

        file_path = Path(result.file_path)
        return {
            "success": file_path.exists() and file_path.stat().st_size > 0,
            "file_path": str(file_path.absolute()),
            "file_size": file_path.stat().st_size if file_path.exists() else result.file_size,
            "quality": level,
        }
    except (DownloadException, OSError, ValueError) as exc:
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        return {"success": False, "error": f"unexpected download check failure: {exc}"}


def parse_fallback_song_ids(primary_song_id: int, raw_value: Any, maximum: int = 20) -> List[int]:
    """Return deduplicated fallback IDs, excluding the primary song."""
    raw_text = str(raw_value or "")
    song_ids: List[int] = []
    for chunk in raw_text.replace(",", " ").split():
        try:
            song_id = int(chunk.strip())
        except (TypeError, ValueError):
            continue
        if song_id > 0 and song_id != primary_song_id and song_id not in song_ids:
            song_ids.append(song_id)
        if len(song_ids) >= maximum:
            break
    return song_ids


def summarize_parse_for_report(result: Dict[str, Any]) -> Dict[str, Any]:
    """Keep parse evidence useful without retaining playable URLs."""
    status = result.get("parse_status")
    failure_summary = result.get("failure_summary")
    if not status:
        described = describe_parse_result(
            str(result.get("requested_level") or "unknown"),
            result.get("api_level"),
            bool(result.get("url_present") or result.get("url") or result.get("success")),
            bool(result.get("quality_satisfied")),
            bool(result.get("quality_downgraded")),
        )
        status = described["parse_status"]
        failure_summary = failure_summary or described["failure_summary"]
    summary = {
        "success": bool(result.get("success")),
        "skipped": bool(result.get("skipped")),
        "reason": result.get("reason", ""),
        "song_id": result.get("song_id"),
        "name": result.get("name", ""),
        "artist": result.get("artist", ""),
        "requested_level": result.get("requested_level"),
        "api_level": result.get("api_level"),
        "parse_status": status,
        "failure_summary": failure_summary or "",
        "quality_satisfied": bool(result.get("quality_satisfied")),
        "quality_downgraded": bool(result.get("quality_downgraded")),
        "type": result.get("type"),
        "size": result.get("size"),
        "bitrate": result.get("bitrate"),
        "url_present": bool(result.get("url_present") or result.get("url")),
        "error_code": result.get("error_code", ""),
        "error": result.get("error", ""),
    }
    if isinstance(result.get("cookie_used"), dict):
        summary["cookie_used"] = result["cookie_used"]
    if isinstance(result.get("parse_attempts"), list):
        summary["parse_attempts"] = result["parse_attempts"]
    if isinstance(result.get("failure_diagnostics"), dict):
        summary["failure_diagnostics"] = result["failure_diagnostics"]
    return summary


def scan_fallback_parses(
    song_ids: List[int],
    level: str,
    cookie: Optional[str] = None,
    cookie_file: Optional[str] = None,
) -> Dict[str, Any]:
    """Try fallback songs until one proves the requested quality."""
    results = []
    selected_parse: Optional[Dict[str, Any]] = None
    for song_id in song_ids:
        result = check_parse(song_id, level, cookie, cookie_file)
        results.append(summarize_parse_for_report(result))
        if result.get("success") and result.get("quality_satisfied"):
            selected_parse = result
            break

    return {
        "requested_level": level,
        "candidate_song_ids": song_ids,
        "results": results,
        "found_usable_candidate": selected_parse is not None,
        "selected_song_id": selected_parse.get("song_id") if selected_parse else None,
        "_selected_parse": selected_parse,
    }


def checks_passed(items: Iterable[Dict[str, Any]]) -> bool:
    return all(bool(item.get("success", item.get("reachable", False))) for item in items)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check NetEase login cookie and song parsing end to end.")
    parser.add_argument("--song-id", type=int, default=DEFAULT_PARSE_SONG_ID, help="Song ID used for parse verification")
    parser.add_argument("--level", default="lossless", help="Requested quality level")
    parser.add_argument("--qr-login", action="store_true", help="Generate QR login and wait for confirmation")
    parser.add_argument("--qr-timeout", type=int, default=180, help="QR login wait timeout in seconds")
    parser.add_argument("--qr-interval", type=int, default=3, help="QR polling interval in seconds")
    parser.add_argument("--qr-image-output", help="Write the login QR image to this PNG path")
    parser.add_argument("--browser-login", action="store_true", help="Open a temporary browser and persist its NetEase Cookie before parsing")
    parser.add_argument("--browser-timeout", type=int, default=240, help="Browser login wait timeout in seconds")
    parser.add_argument("--browser-executable", help="Path to Chrome or Edge used for --browser-login")
    parser.add_argument("--browser-url", default="https://music.163.com/#/login", help="NetEase login URL opened for --browser-login")
    parser.add_argument("--download", action="store_true", help="After parsing, download the resolved audio file")
    parser.add_argument("--download-dir", default="runtime/downloads", help="Directory used for --download output")
    parser.add_argument("--fallback-song-ids", default="185668,33894312", help="Comma/space separated song IDs scanned when the primary parse is downgraded")
    parser.add_argument("--cookie", help="Raw NetEase Cookie used for this self-check only; not written to disk")
    parser.add_argument("--cookie-file", help="Cookie file used for this self-check instead of the default COOKIE_FILE path")
    parser.add_argument("--probe-account", action="store_true", help="Confirm the resolved Cookie with NetEase account/profile API")
    parser.add_argument("--output", help="Write JSON report to this path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    requested_level = normalize_quality_level(args.level)
    check_cookie = getattr(args, "cookie", None)
    check_cookie_file = getattr(args, "cookie_file", None)
    probe_account = getattr(args, "probe_account", False) is True
    report: Dict[str, Any] = {
        "network": check_network(),
        "cookie_before": cookie_status(check_cookie, check_cookie_file),
    }

    qr_login_success = False
    browser_login_success = False
    if args.qr_login and report["network"]["reachable"]:
        report["qr_login"] = qr_login(args.qr_timeout, args.qr_interval, args.qr_image_output)
        qr_login_success = bool(report["qr_login"].get("success"))
        report["cookie_after"] = cookie_status()
    elif args.qr_login:
        report["qr_login"] = {
            "success": False,
            "skipped": True,
            "reason": "network is not reachable",
        }

    browser_login_requested = getattr(args, "browser_login", False) is True
    if browser_login_requested and report["network"]["reachable"]:
        report["browser_login"] = browser_login(
            getattr(args, "browser_timeout", 240),
            getattr(args, "browser_executable", None),
            getattr(args, "browser_url", "https://music.163.com/#/login"),
        )
        browser_login_success = bool(report["browser_login"].get("success"))
        report["cookie_after"] = cookie_status()
    elif browser_login_requested:
        report["browser_login"] = {
            "success": False,
            "skipped": True,
            "reason": "network is not reachable",
        }

    login_written_cookie = qr_login_success or browser_login_success
    parse_cookie = None if login_written_cookie else check_cookie
    parse_cookie_file = None if login_written_cookie else check_cookie_file
    if probe_account:
        if report["network"]["reachable"]:
            report["account_probe"] = account_probe(parse_cookie, parse_cookie_file)
        else:
            report["account_probe"] = {
                "checked": False,
                "logged_in": False,
                "skipped": True,
                "reason": "network is not reachable",
            }

    if report["network"]["reachable"]:
        report["parse"] = check_parse(args.song_id, requested_level, parse_cookie, parse_cookie_file)
        if not report["parse"].get("quality_satisfied"):
            fallback_ids = parse_fallback_song_ids(
                int(args.song_id),
                getattr(args, "fallback_song_ids", ""),
            )
            if fallback_ids:
                report["fallback_scan"] = scan_fallback_parses(
                    fallback_ids,
                    requested_level,
                    parse_cookie,
                    parse_cookie_file,
                )
    else:
        report["parse"] = {
            "success": False,
            "skipped": True,
            "reason": "network is not reachable",
        }

    effective_parse = report.get("parse", {})
    if not effective_parse.get("quality_satisfied"):
        effective_parse = (report.get("fallback_scan") or {}).get("_selected_parse") or effective_parse

    if args.download:
        if report["network"]["reachable"] and effective_parse.get("success") and effective_parse.get("quality_satisfied"):
            report["download"] = check_download(effective_parse, requested_level, args.download_dir)
        else:
            report["download"] = {
                "success": False,
                "skipped": True,
                "reason": "parse did not complete successfully at the requested quality",
            }

    if isinstance(report.get("fallback_scan"), dict):
        selected_parse = report["fallback_scan"].pop("_selected_parse", None)
        if selected_parse:
            report["effective_parse"] = summarize_parse_for_report(selected_parse)
            report["fallback_scan"]["selected_parse"] = report["effective_parse"]
    if isinstance(report.get("parse"), dict):
        report["parse"] = summarize_parse_for_report(report["parse"])

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text + "\n", encoding="utf-8")
    print(text)

    passed = (
        report["network"]["reachable"]
        and effective_parse.get("success")
        and effective_parse.get("quality_satisfied")
    )
    if args.download:
        passed = passed and report.get("download", {}).get("success", False)
    if args.qr_login:
        passed = passed and report.get("qr_login", {}).get("success", False)
    if browser_login_requested:
        passed = passed and report.get("browser_login", {}).get("success", False)
    if probe_account:
        passed = passed and report.get("account_probe", {}).get("logged_in", False)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
