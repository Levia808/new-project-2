"""Find songs that actually satisfy the requested NetEase quality.

This is a diagnostic helper for real accounts. It does not bypass NetEase
limits; it only reports what the official URL API returns for each song ID.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from music_api import normalize_quality_level  # noqa: E402
from tools.parse_self_check import check_network, check_parse, cookie_status  # noqa: E402


def summarize(results: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    items = list(results)
    satisfied = [item for item in items if item.get("quality_satisfied")]
    downgraded = [item for item in items if item.get("quality_downgraded")]
    unresolved = [item for item in items if not item.get("success")]
    return {
        "total": len(items),
        "satisfied_count": len(satisfied),
        "downgraded_count": len(downgraded),
        "unresolved_count": len(unresolved),
        "satisfied_song_ids": [item.get("song_id") for item in satisfied],
        "downgraded_song_ids": [item.get("song_id") for item in downgraded],
        "unresolved_song_ids": [item.get("song_id") for item in unresolved],
        "found_usable_candidate": bool(satisfied),
    }


def scan(
    song_ids: Iterable[int],
    level: str,
    cookie: str = "",
    cookie_file: str = "",
) -> Dict[str, Any]:
    level = normalize_quality_level(level)
    network = check_network()
    cookies = cookie_status(cookie, cookie_file) if cookie or cookie_file else cookie_status()
    results: List[Dict[str, Any]] = []

    if not network.get("reachable"):
        return {
            "level": level,
            "network": network,
            "cookie": cookies,
            "results": results,
            "summary": summarize(results),
            "skipped": True,
            "reason": "network is not reachable",
        }

    for song_id in song_ids:
        if cookie or cookie_file:
            result = check_parse(int(song_id), level, cookie or None, cookie_file or None)
        else:
            result = check_parse(int(song_id), level)
        results.append({
            "song_id": int(song_id),
            "success": bool(result.get("success")),
            "name": result.get("name", ""),
            "artist": result.get("artist", ""),
            "requested_level": result.get("requested_level", level),
            "api_level": result.get("api_level"),
            "quality_satisfied": bool(result.get("quality_satisfied")),
            "quality_downgraded": bool(result.get("quality_downgraded")),
            "type": result.get("type"),
            "size": result.get("size"),
            "bitrate": result.get("bitrate"),
            "url_present": bool(result.get("url_present")),
            "failure_diagnostics": result.get("failure_diagnostics", {}),
            "error": result.get("error", ""),
        })

    return {
        "level": level,
        "network": network,
        "cookie": cookies,
        "results": results,
        "summary": summarize(results),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan song IDs for real high-quality NetEase parse candidates.")
    parser.add_argument("song_ids", nargs="+", type=int, help="NetEase song IDs to test")
    parser.add_argument("--level", default="lossless", help="Requested quality level")
    parser.add_argument("--cookie", help="Raw NetEase Cookie used for this scan only; not written to disk")
    parser.add_argument("--cookie-file", help="Cookie file used for this scan instead of the default COOKIE_FILE path")
    parser.add_argument("--output", help="Write JSON report to this path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = scan(args.song_ids, args.level, args.cookie or "", args.cookie_file or "")
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["summary"]["found_usable_candidate"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
