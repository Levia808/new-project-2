"""Generate a NetEase QR login and write the returned member Cookie.

This is a login-only wrapper around the existing QR login implementation. It
does not read browser cookie stores or handle account passwords.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from music_api import get_cookie_write_file_path, normalize_quality_level, parse_cookie_string  # noqa: E402
from tools.parse_self_check import (  # noqa: E402
    DEFAULT_PARSE_SONG_ID,
    account_probe,
    check_download,
    check_network,
    check_parse,
    cookie_status,
    describe_parse_result,
    qr_login,
    write_cookie,
)


def qr_login_probe_reachable(network: Dict[str, Any]) -> bool:
    """Return whether the QR login creation endpoint appears reachable."""
    post_probes = network.get("post_probes") or []
    for probe in post_probes:
        if "qrcode/unikey" in str(probe.get("url", "")):
            return bool(probe.get("reachable"))
    return bool(network.get("reachable"))


def login_network_report() -> Dict[str, Any]:
    """Return network diagnostics with login-specific remediation text."""
    network = check_network()
    remediation_steps = list(network.get("remediation_steps") or [])
    if remediation_steps:
        remediation_steps = [
            "Run this login command again after network access is allowed."
            if "--qr-login" in step
            else step
            for step in remediation_steps
        ]
        network["remediation_steps"] = remediation_steps
    return network


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Log in to NetEase by QR code and write MUSIC_U Cookie.")
    parser.add_argument("--timeout", type=int, default=180, help="QR login wait timeout in seconds")
    parser.add_argument("--interval", type=int, default=3, help="QR polling interval in seconds")
    parser.add_argument("--qr-image-output", help="Write the login QR image to this PNG path")
    parser.add_argument("--output", help="Write a masked JSON login report to this path")
    parser.add_argument("--force", action="store_true", help="Skip network preflight and try QR login directly")
    parser.add_argument("--browser-login", action="store_true", help="Open a temporary browser, wait for NetEase web login, then persist its Cookie")
    parser.add_argument("--browser-timeout", type=int, default=240, help="Browser login wait timeout in seconds")
    parser.add_argument("--browser-executable", help="Path to Chrome or Edge used for --browser-login")
    parser.add_argument("--browser-url", default="https://music.163.com/#/login", help="NetEase login URL opened for --browser-login")
    parser.add_argument("--cookie", help="Persist this raw NetEase Cookie instead of starting QR login")
    parser.add_argument("--cookie-file", help="Read a raw NetEase Cookie from this text file and persist it")
    parser.add_argument("--cookie-stdin", action="store_true", help="Read a raw NetEase Cookie from stdin and persist it")
    parser.add_argument("--verify-account", action="store_true", help="Confirm the saved Cookie with NetEase account/profile API")
    parser.add_argument("--verify-parse", action="store_true", help="After login, verify parsing at the requested quality")
    parser.add_argument("--song-id", type=int, default=DEFAULT_PARSE_SONG_ID, help="Song ID used for --verify-parse")
    parser.add_argument("--fallback-song-ids", default="185668,33894312", help="Comma/space separated song IDs scanned when the primary parse is downgraded")
    parser.add_argument("--level", default="lossless", help="Requested quality used for --verify-parse")
    parser.add_argument("--download", action="store_true", help="After --verify-parse, download the resolved audio file")
    parser.add_argument("--download-dir", default="runtime/downloads", help="Directory used for --download output")
    return parser.parse_args()


class CDPWebSocket:
    """Minimal Chrome DevTools WebSocket client using only the standard library."""

    def __init__(self, ws_url: str, timeout: float = 5.0) -> None:
        parsed = urllib.parse.urlparse(ws_url)
        if parsed.scheme != "ws":
            raise ValueError(f"unsupported DevTools WebSocket URL: {ws_url}")
        self.host = parsed.hostname or "127.0.0.1"
        self.port = parsed.port or 80
        self.path = parsed.path or "/"
        if parsed.query:
            self.path += f"?{parsed.query}"
        self.timeout = timeout
        self.sock: Optional[socket.socket] = None
        self.next_id = 1

    def __enter__(self) -> "CDPWebSocket":
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        sock.settimeout(self.timeout)
        request = (
            f"GET {self.path} HTTP/1.1\r\n"
            f"Host: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        )
        sock.sendall(request.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response += chunk
        if b" 101 " not in response.split(b"\r\n", 1)[0]:
            sock.close()
            raise ConnectionError("Chrome DevTools WebSocket handshake failed")
        self.sock = sock
        return self

    def __exit__(self, *_exc: object) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            finally:
                self.sock = None

    def call(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 8.0) -> Dict[str, Any]:
        message_id = self.next_id
        self.next_id += 1
        self._send_json({"id": message_id, "method": method, "params": params or {}})
        deadline = time.time() + timeout
        while time.time() < deadline:
            message = self._recv_json()
            if message.get("id") == message_id:
                if "error" in message:
                    raise RuntimeError(message["error"].get("message", "DevTools command failed"))
                return message.get("result") or {}
        raise TimeoutError(f"DevTools command timed out: {method}")

    def _send_json(self, payload: Dict[str, Any]) -> None:
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if self.sock is None:
            raise ConnectionError("DevTools WebSocket is not connected")
        header = bytearray([0x81])
        length = len(data)
        if length < 126:
            header.append(0x80 | length)
        elif length <= 0xFFFF:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(data))
        self.sock.sendall(bytes(header) + mask + masked)

    def _recv_json(self) -> Dict[str, Any]:
        while True:
            payload, opcode = self._recv_frame()
            if opcode == 1:
                return json.loads(payload.decode("utf-8"))
            if opcode == 8:
                raise ConnectionError("DevTools WebSocket closed")
            if opcode == 9:
                self._send_pong(payload)

    def _recv_frame(self) -> tuple[bytes, int]:
        if self.sock is None:
            raise ConnectionError("DevTools WebSocket is not connected")
        first = self._recv_exact(2)
        opcode = first[0] & 0x0F
        masked = bool(first[1] & 0x80)
        length = first[1] & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8))[0]
        mask = self._recv_exact(4) if masked else b""
        payload = self._recv_exact(length)
        if masked:
            payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        return payload, opcode

    def _recv_exact(self, length: int) -> bytes:
        if self.sock is None:
            raise ConnectionError("DevTools WebSocket is not connected")
        chunks = bytearray()
        while len(chunks) < length:
            chunk = self.sock.recv(length - len(chunks))
            if not chunk:
                raise ConnectionError("DevTools WebSocket disconnected")
            chunks.extend(chunk)
        return bytes(chunks)

    def _send_pong(self, payload: bytes) -> None:
        if self.sock is None:
            return
        header = bytearray([0x8A, 0x80 | len(payload)])
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.sock.sendall(bytes(header) + mask + masked)


def reserve_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def find_browser_executable(explicit_path: Optional[str] = None) -> str:
    """Locate a Chromium-based browser without reading existing browser profiles."""
    candidates: List[str] = []
    if explicit_path:
        candidates.append(explicit_path)

    for command in ("msedge", "chrome", "chromium", "brave"):
        found = shutil.which(command)
        if found:
            candidates.append(found)

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    program_files = [os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", "")]
    candidates.extend([
        str(Path(local_app_data) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        str(Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"),
    ])
    for root in program_files:
        if root:
            candidates.extend([
                str(Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(root) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"),
            ])

    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(Path(candidate))
    raise FileNotFoundError("未找到 Chrome/Edge，可通过 --browser-executable 指定浏览器路径")


def fetch_cdp_json(port: int, path: str, timeout: float = 3.0) -> Any:
    url = f"http://127.0.0.1:{port}{path}"
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_for_cdp_page(port: int, timeout: int) -> str:
    deadline = time.time() + timeout
    last_error = ""
    while time.time() < deadline:
        try:
            targets = fetch_cdp_json(port, "/json/list")
            for target in targets:
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return str(target["webSocketDebuggerUrl"])
        except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
            last_error = str(exc)
        time.sleep(0.5)
    raise TimeoutError(f"等待浏览器 DevTools 页面超时: {last_error}")


def extract_netease_cookies(browser_cookies: List[Dict[str, Any]]) -> Dict[str, str]:
    """Extract NetEase cookies from CDP cookie objects without exposing values."""
    selected: Dict[str, str] = {}
    selected_priority: Dict[str, int] = {}
    now = time.time()

    def domain_priority(domain: str) -> int:
        if domain == "music.163.com" or domain.endswith(".music.163.com"):
            return 40
        if domain == "163.com" or domain.endswith(".163.com"):
            return 30
        if domain == "126.net" or domain.endswith(".126.net"):
            return 20
        return 0

    for item in browser_cookies:
        domain = str(item.get("domain", "")).lstrip(".").lower()
        name = str(item.get("name", "")).strip()
        value = str(item.get("value", "")).strip()
        if not name or not value:
            continue
        priority = domain_priority(domain)
        if not priority:
            continue
        expires = item.get("expires")
        if isinstance(expires, (int, float)) and expires > 0 and expires < now:
            continue
        if priority >= selected_priority.get(name, -1):
            selected[name] = value
            selected_priority[name] = priority
    return selected


def get_browser_cookies(ws_url: str) -> List[Dict[str, Any]]:
    with CDPWebSocket(ws_url) as client:
        try:
            client.call("Network.enable")
            result = client.call("Network.getAllCookies")
        except RuntimeError:
            result = client.call("Storage.getCookies")
    cookies = result.get("cookies") or []
    return cookies if isinstance(cookies, list) else []


def browser_cookie_login(timeout: int, browser_executable: Optional[str], browser_url: str) -> Dict[str, Any]:
    """Open a temporary browser profile and return cookies after the user logs in."""
    timeout = max(10, min(int(timeout or 240), 600))
    browser_path = find_browser_executable(browser_executable)
    port = reserve_local_port()
    profile_dir = tempfile.mkdtemp(prefix="netease-cookie-login-")
    process = None
    try:
        process = subprocess.Popen([
            browser_path,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--new-window",
            browser_url,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print("A temporary browser window was opened for NetEase login.")
        print("Complete the login there; this tool will only read cookies from that temporary session.")
        ws_url = wait_for_cdp_page(port, min(timeout, 30))
        deadline = time.time() + timeout
        last_cookie_count = 0
        while time.time() < deadline:
            browser_cookies = get_browser_cookies(ws_url)
            cookies = extract_netease_cookies(browser_cookies)
            last_cookie_count = len(cookies)
            if cookies.get("MUSIC_U"):
                return {
                    "success": True,
                    "method": "browser_cookie",
                    "cookie_count": last_cookie_count,
                    "has_music_u": True,
                    "cookies": cookies,
                }
            if process.poll() is not None:
                break
            time.sleep(2)

        return {
            "success": False,
            "method": "browser_cookie",
            "stage": "wait_cookie",
            "cookie_count": last_cookie_count,
            "has_music_u": False,
            "error": "Login timed out or MUSIC_U was not detected from the temporary NetEase browser session.",
        }
    except Exception as exc:
        return {
            "success": False,
            "method": "browser_cookie",
            "stage": "browser",
            "error": str(exc),
        }
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)


def read_cookie_from_sources(args: argparse.Namespace) -> Optional[str]:
    """Resolve an explicit Cookie without forcing users to expose it in argv."""
    cookie_arg = getattr(args, "cookie", None)
    if isinstance(cookie_arg, str) and cookie_arg.strip():
        return cookie_arg.strip()

    if getattr(args, "cookie_stdin", False) is True:
        cookie_text = sys.stdin.read()
        return cookie_text.strip() or None

    cookie_file = getattr(args, "cookie_file", None)
    if isinstance(cookie_file, str) and cookie_file.strip():
        return Path(cookie_file).read_text(encoding="utf-8").strip() or None

    env_cookie = os.environ.get("NETEASE_COOKIE")
    if isinstance(env_cookie, str) and env_cookie.strip():
        return env_cookie.strip()

    return None


def snapshot_cookie_file() -> Dict[str, Any]:
    """Capture the active Cookie file without exposing values in reports."""
    cookie_file = Path(get_cookie_write_file_path())
    try:
        return {
            "cookie_file": cookie_file,
            "existed": cookie_file.exists(),
            "content": cookie_file.read_text(encoding="utf-8") if cookie_file.exists() else "",
        }
    except OSError:
        return {
            "cookie_file": cookie_file,
            "existed": False,
            "content": "",
        }


def restore_cookie_file(snapshot: Dict[str, Any]) -> bool:
    """Restore a Cookie snapshot after failed verification."""
    cookie_file = Path(snapshot.get("cookie_file") or get_cookie_write_file_path())
    try:
        if snapshot.get("existed"):
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            cookie_file.write_text(str(snapshot.get("content") or ""), encoding="utf-8")
        else:
            cookie_file.unlink(missing_ok=True)
        return True
    except OSError:
        return False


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


def default_login_report_path() -> Path:
    """Return the default masked login report path beside the active Cookie store."""
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    cookie_file = Path(get_cookie_write_file_path())
    runtime_dir = cookie_file.parent.parent if cookie_file.parent.name == "config" else ROOT / "runtime"
    return runtime_dir / "reports" / f"v1_{timestamp}_auto_cookie_login_report.json"


def summarize_parse_for_report(result: Dict[str, Any]) -> Dict[str, Any]:
    """Keep parse evidence useful without retaining playable URLs in scans."""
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
    return {
        "success": bool(result.get("success")),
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
        "url_present": bool(result.get("url_present") or result.get("url")),
        "error_code": result.get("error_code", ""),
        "error": result.get("error", ""),
    }


def scan_fallback_parses(song_ids: List[int], level: str) -> Dict[str, Any]:
    """Try fallback songs until one proves the requested quality."""
    results = []
    selected_parse: Optional[Dict[str, Any]] = None
    for song_id in song_ids:
        result = check_parse(song_id, level)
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


def main() -> int:
    args = parse_args()
    requested_level = normalize_quality_level(args.level)
    cookie_arg = read_cookie_from_sources(args)
    force_arg = getattr(args, "force", False) is True
    browser_login_arg = getattr(args, "browser_login", False) is True
    persisted_cookie_snapshot = None
    report: Dict[str, Any] = {
        "cookie_before": cookie_status(),
    }

    if cookie_arg:
        try:
            parsed_cookie = parse_cookie_string(cookie_arg)
            persisted_cookie_snapshot = snapshot_cookie_file()
            write_cookie(parsed_cookie)
            report["login"] = {
                "success": True,
                "method": "manual_cookie",
            }
        except ValueError as exc:
            report["login"] = {
                "success": False,
                "method": "manual_cookie",
                "error": str(exc),
            }
        report["cookie_after"] = cookie_status()
    elif browser_login_arg:
        browser_result = browser_cookie_login(
            getattr(args, "browser_timeout", 240),
            getattr(args, "browser_executable", None),
            getattr(args, "browser_url", "https://music.163.com/#/login"),
        )
        browser_cookies = browser_result.pop("cookies", {})
        report["login"] = browser_result
        if browser_result.get("success"):
            try:
                persisted_cookie_snapshot = snapshot_cookie_file()
                write_cookie(browser_cookies)
            except ValueError as exc:
                report["login"] = {
                    "success": False,
                    "method": "browser_cookie",
                    "error": str(exc),
                }
        report["cookie_after"] = cookie_status()
    elif force_arg:
        report["network"] = {
            "skipped": True,
            "reason": "forced login attempt",
        }
        report["login"] = qr_login(args.timeout, args.interval, args.qr_image_output)
        report["cookie_after"] = cookie_status()
    else:
        report["network"] = login_network_report()

    if not cookie_arg and not browser_login_arg and not force_arg and not qr_login_probe_reachable(report["network"]):
        report["login"] = {
            "success": False,
            "skipped": True,
            "reason": "qr login endpoint is not reachable",
        }
    elif not cookie_arg and not browser_login_arg and not force_arg:
        report["login"] = qr_login(args.timeout, args.interval, args.qr_image_output)
        report["cookie_after"] = cookie_status()

    verify_parse = getattr(args, "verify_parse", False) is True
    verify_account = getattr(args, "verify_account", False) is True or verify_parse
    if verify_account:
        report["account_probe"] = account_probe()
        if (
            persisted_cookie_snapshot is not None
            and report.get("login", {}).get("success")
            and not report.get("account_probe", {}).get("logged_in")
        ):
            restored = restore_cookie_file(persisted_cookie_snapshot)
            report["login"]["success"] = False
            report["login"]["verified"] = False
            report["login"]["restored_previous_cookie"] = bool(restored and persisted_cookie_snapshot.get("existed"))
            report["login"]["cleared_unverified_cookie"] = bool(restored and not persisted_cookie_snapshot.get("existed"))
            report["cookie_after"] = cookie_status()

    if verify_parse:
        if "network" not in report:
            report["network"] = login_network_report()
        if not report.get("login", {}).get("success"):
            report["parse"] = {
                "success": False,
                "skipped": True,
                "reason": "login did not complete successfully",
            }
        elif not report.get("cookie_after", {}).get("usable_for_member"):
            report["parse"] = {
                "success": False,
                "skipped": True,
                "reason": "saved Cookie is not usable for member parsing",
            }
        elif not report.get("network", {}).get("reachable"):
            report["parse"] = {
                "success": False,
                "skipped": True,
                "reason": "network is not reachable",
            }
        else:
            report["parse"] = check_parse(args.song_id, requested_level)
            if not report["parse"].get("quality_satisfied"):
                fallback_ids = parse_fallback_song_ids(
                    int(args.song_id),
                    getattr(args, "fallback_song_ids", ""),
                )
                if fallback_ids:
                    report["fallback_scan"] = scan_fallback_parses(fallback_ids, requested_level)

        if getattr(args, "download", False) is True:
            effective_parse = report.get("parse", {})
            if not effective_parse.get("quality_satisfied"):
                effective_parse = (report.get("fallback_scan") or {}).get("_selected_parse") or effective_parse
            if (
                report.get("network", {}).get("reachable")
                and effective_parse.get("success")
                and effective_parse.get("quality_satisfied")
            ):
                report["download"] = check_download(effective_parse, requested_level, args.download_dir)
            else:
                report["download"] = {
                    "success": False,
                    "skipped": True,
                    "reason": "parse did not complete successfully at the requested quality",
                }

    fallback_scan = report.get("fallback_scan")
    if isinstance(fallback_scan, dict) and fallback_scan.get("_selected_parse"):
        fallback_scan["selected_parse"] = summarize_parse_for_report(fallback_scan["_selected_parse"])
        fallback_scan.pop("_selected_parse", None)
    if isinstance(report.get("parse"), dict):
        report["parse"] = summarize_parse_for_report(report["parse"])

    text = json.dumps(report, ensure_ascii=False, indent=2)
    output_path = Path(args.output) if args.output else default_login_report_path()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text + "\n", encoding="utf-8")
    print(text)

    passed = bool(report.get("login", {}).get("success") and report.get("cookie_after", {}).get("usable_for_member"))
    if verify_account:
        passed = passed and bool(report.get("account_probe", {}).get("logged_in"))
    if verify_parse:
        effective_parse_satisfied = bool(
            report.get("parse", {}).get("success")
            and report.get("parse", {}).get("quality_satisfied")
        ) or bool((report.get("fallback_scan") or {}).get("found_usable_candidate"))
        passed = passed and effective_parse_satisfied
        if getattr(args, "download", False) is True:
            passed = passed and bool(report.get("download", {}).get("success"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
