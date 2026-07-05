"""Audit parsed NetEase Music quality against downloaded audio metadata.

This script verifies two different things:
- What the NetEase API actually returned for a requested quality level.
- What the downloaded audio file really contains according to ffprobe.

It intentionally does not rely on the file extension alone.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from music_api import APIException, is_quality_downgraded, is_quality_satisfied, name_v1, normalize_quality_level, url_v1  # noqa: E402
from music_downloader import DownloadException, MusicDownloader, MusicInfo  # noqa: E402
from tools.parse_self_check import account_probe, cookie_status_from_cookies, resolve_check_cookies  # noqa: E402


LOSSLESS_CODECS = {"flac", "alac", "pcm_s16le", "pcm_s24le", "pcm_s32le", "wavpack"}
LOSSY_CODECS = {"mp3", "aac", "m4a", "mp4a", "opus"}
DOLBY_CODECS = {"eac3", "ac3", "aac", "mp4a"}


LEVEL_EXPECTATIONS: Dict[str, Dict[str, Any]] = {
    "standard": {
        "label": "标准音质",
        "expected_container": "lossy",
        "max_bitrate": 160_000,
        "notes": "通常应为约 128 kbps 的有损音频，具体以网易云接口返回 br 为准。",
    },
    "exhigh": {
        "label": "极高音质",
        "expected_container": "lossy",
        "min_bitrate": 256_000,
        "max_bitrate": 360_000,
        "notes": "通常应为约 320 kbps 的有损音频，具体以网易云接口返回 br 为准。",
    },
    "lossless": {
        "label": "无损音质",
        "expected_container": "lossless",
        "min_sample_rate": 44_100,
        "min_bits_per_sample": 16,
        "notes": "应为无损编码，常见为 FLAC/ALAC/WAV。",
    },
    "hires": {
        "label": "Hi-Res",
        "expected_container": "lossless",
        "hires": True,
        "notes": "技术上应高于 CD 规格，即采样率高于 44.1 kHz 或位深高于 16-bit。",
    },
    "sky": {
        "label": "沉浸环绕声",
        "expected_container": "platform_specific",
        "notes": "网易云沉浸声属于平台特定格式，本脚本记录实测编码和声道数。",
    },
    "jyeffect": {
        "label": "高清环绕声",
        "expected_container": "platform_specific",
        "notes": "网易云环绕声属于平台特定格式，本脚本记录实测编码和声道数。",
    },
    "jymaster": {
        "label": "超清母带",
        "expected_container": "lossless",
        "hires": True,
        "notes": "应至少为无损，并优先检查是否达到高解析规格。",
    },
    "dolby": {
        "label": "杜比全景声",
        "expected_container": "dolby",
        "notes": "优先检查 E-AC-3/AC-3/AAC 类编码、声道数和容器信息。",
    },
}


@dataclass
class FileProbe:
    path: str
    exists: bool
    size: int = 0
    format_name: str = ""
    duration: Optional[float] = None
    bit_rate: Optional[int] = None
    audio_bit_rate: Optional[int] = None
    format_bit_rate: Optional[int] = None
    codec_name: str = ""
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    bits_per_sample: Optional[int] = None
    raw: Optional[Dict[str, Any]] = None
    error: str = ""


@dataclass
class QualityAudit:
    song_id: int
    requested_level: str
    api: Dict[str, Any]
    download: Dict[str, Any]
    probe: Optional[Dict[str, Any]]
    checks: List[Dict[str, Any]]
    passed: bool


def parse_int(value: Any) -> Optional[int]:
    try:
        if value in (None, ""):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def run_ffprobe(path: Path, ffprobe: str = "ffprobe") -> FileProbe:
    if not path.exists():
        return FileProbe(path=str(path), exists=False, error="file does not exist")

    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    try:
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8")
        raw = json.loads(completed.stdout or "{}")
    except FileNotFoundError:
        return FileProbe(path=str(path), exists=True, size=path.stat().st_size, error="ffprobe not found")
    except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        return FileProbe(path=str(path), exists=True, size=path.stat().st_size, error=str(exc))

    audio_stream = next((stream for stream in raw.get("streams", []) if stream.get("codec_type") == "audio"), {})
    fmt = raw.get("format", {})
    return FileProbe(
        path=str(path),
        exists=True,
        size=path.stat().st_size,
        format_name=str(fmt.get("format_name", "")),
        duration=float(fmt["duration"]) if fmt.get("duration") else None,
        bit_rate=parse_int(audio_stream.get("bit_rate") or fmt.get("bit_rate")),
        audio_bit_rate=parse_int(audio_stream.get("bit_rate")),
        format_bit_rate=parse_int(fmt.get("bit_rate")),
        codec_name=str(audio_stream.get("codec_name", "")),
        sample_rate=parse_int(audio_stream.get("sample_rate")),
        channels=parse_int(audio_stream.get("channels")),
        bits_per_sample=parse_int(
            audio_stream.get("bits_per_raw_sample")
            or audio_stream.get("bits_per_sample")
            or audio_stream.get("bits_per_coded_sample")
        ),
        raw=raw,
    )


def add_check(checks: List[Dict[str, Any]], name: str, passed: bool, detail: str, severity: str = "error") -> None:
    checks.append({
        "name": name,
        "passed": bool(passed),
        "severity": severity,
        "detail": detail,
    })


def evaluate_quality(level: str, api_data: Dict[str, Any], probe: Optional[FileProbe]) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []
    expectation = LEVEL_EXPECTATIONS.get(level, {})
    api_level = api_data.get("level")
    api_url = api_data.get("url")
    api_type = str(api_data.get("type") or "").lower()
    api_size = parse_int(api_data.get("size"))
    api_br = parse_int(api_data.get("br"))

    add_check(
        checks,
        "api_quality_satisfies_request",
        bool(api_url) and is_quality_satisfied(level, api_level),
        f"requested={level}, api_level={api_level}",
    )

    add_check(checks, "api_returned_url", bool(api_url), "网易云接口必须返回可下载 URL。")
    add_check(
        checks,
        "api_level_matches_request",
        api_level in (None, level),
        f"requested={level}, api_level={api_level}",
        severity="warning",
    )
    if api_type:
        add_check(checks, "api_returned_type", True, f"api_type={api_type}", severity="info")
    if api_br:
        add_check(checks, "api_returned_bitrate", True, f"api_br={api_br}", severity="info")

    if probe is None:
        add_check(checks, "file_probe", False, "未下载文件，无法验证真实音频参数。", severity="warning")
        return checks

    add_check(checks, "file_exists", probe.exists, probe.error or probe.path)
    if not probe.exists or probe.error:
        add_check(checks, "ffprobe_readable", False, probe.error or "ffprobe failed")
        return checks

    add_check(checks, "ffprobe_readable", True, f"codec={probe.codec_name}, format={probe.format_name}", severity="info")

    if api_size:
        tolerance = max(2 * 1024 * 1024, int(api_size * 0.10))
        size_delta = abs(probe.size - api_size)
        has_attached_cover = any(
            stream.get("codec_type") == "video" and stream.get("disposition", {}).get("attached_pic") == 1
            for stream in (probe.raw or {}).get("streams", [])
        )
        size_detail = f"api_size={api_size}, file_size={probe.size}, delta={size_delta}, tolerance={tolerance}"
        if has_attached_cover and size_delta > tolerance:
            size_detail += "; downloaded file includes embedded cover/metadata, so compare audio stream bitrate for quality"
        add_check(
            checks,
            "file_size_close_to_api_size",
            size_delta <= tolerance,
            size_detail,
            severity="warning",
        )

    codec = (probe.codec_name or "").lower()
    expected_container = expectation.get("expected_container")
    if expected_container == "lossless":
        add_check(checks, "codec_is_lossless", codec in LOSSLESS_CODECS, f"codec={codec}, expected one of {sorted(LOSSLESS_CODECS)}")
    elif expected_container == "lossy":
        add_check(checks, "codec_is_lossy", codec in LOSSY_CODECS or api_type in LOSSY_CODECS, f"codec={codec}, api_type={api_type}")
    elif expected_container == "dolby":
        add_check(checks, "codec_can_carry_dolby", codec in DOLBY_CODECS or api_type in {"mp4", "m4a"}, f"codec={codec}, api_type={api_type}", severity="warning")

    min_bitrate = expectation.get("min_bitrate")
    max_bitrate = expectation.get("max_bitrate")
    measured_br = api_br or probe.audio_bit_rate or probe.bit_rate
    if min_bitrate and measured_br:
        add_check(checks, "bitrate_above_expected_min", measured_br >= min_bitrate, f"bitrate={measured_br}, min={min_bitrate}")
    if max_bitrate and measured_br:
        add_check(checks, "bitrate_below_expected_max", measured_br <= max_bitrate, f"bitrate={measured_br}, max={max_bitrate}", severity="warning")

    if expectation.get("min_sample_rate") and probe.sample_rate:
        add_check(checks, "sample_rate_above_expected_min", probe.sample_rate >= expectation["min_sample_rate"], f"sample_rate={probe.sample_rate}")
    if expectation.get("min_bits_per_sample") and probe.bits_per_sample:
        add_check(checks, "bits_per_sample_above_expected_min", probe.bits_per_sample >= expectation["min_bits_per_sample"], f"bits_per_sample={probe.bits_per_sample}")
    elif expectation.get("min_bits_per_sample"):
        add_check(checks, "bits_per_sample_available", False, "ffprobe did not report bit depth", severity="warning")

    if expectation.get("hires"):
        is_hires = bool(
            (probe.sample_rate and probe.sample_rate > 44_100)
            or (probe.bits_per_sample and probe.bits_per_sample > 16)
        )
        add_check(
            checks,
            "hires_above_cd_spec",
            is_hires,
            f"sample_rate={probe.sample_rate}, bits_per_sample={probe.bits_per_sample}; CD spec is 44.1kHz/16-bit",
        )

    return checks


def checks_passed(checks: Iterable[Dict[str, Any]]) -> bool:
    return all(check["passed"] or check["severity"] in {"warning", "info"} for check in checks)


def build_music_info(song_id: int, level: str, api_data: Dict[str, Any], song_detail: Dict[str, Any]) -> MusicInfo:
    song = (song_detail.get("songs") or [{}])[0]
    album = song.get("al") or {}
    artists = "/".join(artist.get("name", "") for artist in song.get("ar", []) if artist.get("name")) or "未知艺术家"
    return MusicInfo(
        id=song_id,
        name=song.get("name", f"song-{song_id}"),
        artists=artists,
        album=album.get("name", "未知专辑"),
        pic_url=album.get("picUrl", ""),
        duration=(song.get("dt", 0) or 0) // 1000,
        track_number=song.get("no", 0) or 0,
        download_url=api_data.get("url", ""),
        file_type=str(api_data.get("type") or "mp3").lower(),
        file_size=api_data.get("size", 0) or 0,
        quality=level,
    )


def audit_one(
    song_id: int,
    level: str,
    download: bool,
    ffprobe: str,
    cookie: Optional[str] = None,
    cookie_file: Optional[str] = None,
    probe_account: bool = False,
) -> QualityAudit:
    level = normalize_quality_level(level)
    resolved = resolve_check_cookies(cookie, cookie_file)
    cookies = resolved["cookies"]
    cookie_status = cookie_status_from_cookies(
        cookies,
        resolved["cookie_file"],
        resolved["source"],
    )
    api_payload: Dict[str, Any] = {
        "cookie": cookie_status,
        "cookie_has_music_u": bool(cookies.get("MUSIC_U")),
        "level_expectation": LEVEL_EXPECTATIONS.get(level, {}),
    }
    download_payload: Dict[str, Any] = {"attempted": False}
    probe: Optional[FileProbe] = None

    if level != "standard" and not cookie_status["usable_for_member"]:
        checks: List[Dict[str, Any]] = []
        add_check(
            checks,
            "member_cookie_usable",
            False,
            "requested member quality requires a real MUSIC_U cookie",
        )
        return QualityAudit(song_id, level, api_payload, download_payload, None, checks, False)

    if probe_account:
        account_probe_result = account_probe(cookie, cookie_file)
        api_payload["account_probe"] = account_probe_result
        if level != "standard" and not account_probe_result.get("logged_in"):
            checks = []
            add_check(
                checks,
                "netease_account_confirmed",
                False,
                account_probe_result.get("message") or "NetEase account profile was not confirmed",
            )
            return QualityAudit(song_id, level, api_payload, download_payload, None, checks, False)

    try:
        detail = name_v1(song_id, cookies)
        url_result = url_v1(song_id, level, cookies)
    except APIException as exc:
        checks: List[Dict[str, Any]] = []
        add_check(checks, "netease_api_request", False, str(exc))
        return QualityAudit(song_id, level, api_payload, download_payload, None, checks, False)

    api_data = (url_result.get("data") or [{}])[0]
    api_payload.update({
        "code": url_result.get("code"),
        "data": api_data,
        "song": (detail.get("songs") or [{}])[0],
        "quality_satisfied": is_quality_satisfied(level, api_data.get("level")),
        "quality_downgraded": is_quality_downgraded(level, api_data.get("level")),
    })

    if download and api_data.get("url"):
        download_payload["attempted"] = True
        downloader = MusicDownloader()
        music_info = build_music_info(song_id, level, api_data, detail)
        try:
            result = downloader.download_music_file(song_id, level, music_info=music_info)
            download_payload.update({
                "success": result.success,
                "file_path": result.file_path,
                "file_size": result.file_size,
                "error_message": result.error_message,
            })
            if result.success and result.file_path:
                probe = run_ffprobe(Path(result.file_path), ffprobe=ffprobe)
        except DownloadException as exc:
            download_payload.update({"success": False, "error_message": str(exc)})
    elif download:
        download_payload.update({"attempted": False, "error_message": "NetEase API did not return a URL"})

    checks = evaluate_quality(level, api_data, probe)
    return QualityAudit(
        song_id=song_id,
        requested_level=level,
        api=api_payload,
        download=download_payload,
        probe=asdict(probe) if probe else None,
        checks=checks,
        passed=checks_passed(checks),
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit NetEase parsed/downloaded audio quality.")
    parser.add_argument("song_ids", nargs="+", type=int, help="NetEase song IDs to audit")
    parser.add_argument(
        "--levels",
        default="standard,exhigh,lossless,hires",
        help="Comma-separated quality levels, for example: standard,exhigh,lossless,hires,jymaster,dolby",
    )
    parser.add_argument("--download", action="store_true", help="Download files and verify ffprobe metadata")
    parser.add_argument("--ffprobe", default=shutil.which("ffprobe") or "ffprobe", help="ffprobe executable path")
    parser.add_argument("--cookie", help="Raw NetEase Cookie used for this audit only; not written to disk")
    parser.add_argument("--cookie-file", help="Cookie file used for this audit instead of the default COOKIE_FILE path")
    parser.add_argument("--probe-account", action="store_true", help="Confirm the resolved Cookie with NetEase account/profile API")
    parser.add_argument("--output", help="Write JSON report to this path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    levels = [normalize_quality_level(level) for level in args.levels.split(",") if level.strip()]
    reports = [
        audit_one(song_id, level, args.download, args.ffprobe, args.cookie, args.cookie_file, args.probe_account)
        for song_id in args.song_ids
        for level in levels
    ]
    payload = {
        "download_enabled": args.download,
        "ffprobe": args.ffprobe,
        "reports": [asdict(report) for report in reports],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if all(report.passed for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
