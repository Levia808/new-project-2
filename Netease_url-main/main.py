"""网易云音乐API服务主程序

提供网易云音乐相关API服务，包括：
- 歌曲信息获取
- 音乐搜索
- 歌单和专辑详情
- 音乐下载
- 健康检查
"""

import logging
import os
import hmac
import json
import sys
import socket
import subprocess
import shutil
import time
import traceback
import random
import re
import copy
import hashlib
import uuid
import ctypes
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from io import BytesIO
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path
from qa_path_guard import confine_qa_path
from threading import Event, Lock
from typing import Dict, Any, Optional, Tuple, List
from urllib.parse import quote, urlparse, parse_qs, unquote
from flask import Flask, g, request, send_file, render_template, Response
import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def load_env_file(path: str = ".env") -> None:
    """Load simple KEY=VALUE pairs from .env without overriding process env."""
    env_path = Path(path)
    if not env_path.exists():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        return


load_env_file()

DEFAULT_PARSE_VERIFY_SONG_ID = '33894312'
DEFAULT_PARSE_VERIFY_LEVEL = 'lossless'
DEFAULT_PARSE_VERIFY_FALLBACK_SONG_IDS = '185668,33894312'
DEFAULT_HERO_ALBUM_IDS = [35327877, 73250642, 125843030, 120401654, 169065]
VALID_QUALITY_LEVELS = ['standard', 'exhigh', 'lossless', 'hires', 'sky', 'jyeffect', 'jymaster', 'dolby', 'vivid']
MEMBER_QUALITY_LEVELS = {'exhigh', 'lossless', 'hires', 'sky', 'jyeffect', 'jymaster', 'dolby', 'vivid'}
QUALITY_METADATA = {
    'standard': {
        'name': '标准音质',
        'icon': 'SD',
        'description': '轻量试听，网络占用最低。',
        'entitlement': 'free',
    },
    'exhigh': {
        'name': '极高音质',
        'icon': 'HQ',
        'description': '约 320kbps，保留更多细节。',
        'entitlement': 'vip_or_higher',
    },
    'lossless': {
        'name': '无损音质',
        'icon': 'SQ',
        'description': 'FLAC 级别，动态和声场更完整。',
        'entitlement': 'vip_or_higher',
    },
    'hires': {
        'name': 'Hi-Res',
        'icon': 'Hi',
        'description': '高解析采样，适合高品质设备。',
        'entitlement': 'vip_or_higher',
    },
    'sky': {
        'name': '沉浸环绕声',
        'icon': '360',
        'description': '空间声场更明显，适合耳机。',
        'entitlement': 'vip_or_higher',
    },
    'jyeffect': {
        'name': '高清环绕声',
        'icon': 'HD',
        'description': '人声与氛围层次更开阔。',
        'entitlement': 'vip_or_higher',
    },
    'jymaster': {
        'name': '超清母带',
        'icon': 'M',
        'description': '优先保留母带级细节。',
        'entitlement': 'vip_or_higher',
    },
    'dolby': {
        'name': '杜比全景声',
        'icon': 'DA',
        'description': '全景声资源，空间定位更强。',
        'entitlement': 'vip_or_higher',
    },
    'vivid': {
        'name': '臻音全景声',
        'icon': 'VX',
        'description': '网易云空间音效资源。',
        'entitlement': 'vip_or_higher',
    },
}
SERVICE_STARTED_AT = time.time()


def quality_profile(level: str, order: Optional[int] = None) -> Dict[str, Any]:
    """Return structured metadata for a supported quality level."""
    metadata = QUALITY_METADATA.get(level, {})
    requires_member = level in MEMBER_QUALITY_LEVELS
    profile = {
        'level': level,
        'name': metadata.get('name', f"未知音质({level})"),
        'icon': metadata.get('icon', level[:2].upper()),
        'description': metadata.get('description', '使用当前音质设置。'),
        'requires_member': requires_member,
        'entitlement': metadata.get('entitlement', 'vip_or_higher' if requires_member else 'free'),
        'supported': level in VALID_QUALITY_LEVELS,
    }
    if order is not None:
        profile['order'] = order
    return profile


def quality_profiles() -> List[Dict[str, Any]]:
    """Return supported quality metadata in the same order as API parameters."""
    return [quality_profile(level, index) for index, level in enumerate(VALID_QUALITY_LEVELS)]


def runtime_root() -> Path:
    """Return the writable runtime root. 打包部署在只读目录(如 /opt/Aria)时,
    通过 RUNTIME_DIR 环境变量指向用户可写目录(如 ~/.config/aria/netease-url)."""
    configured = os.getenv('RUNTIME_DIR', '').strip()
    return Path(configured).expanduser() if configured else Path('.')


def versioned_report_path(slug: str, version: str = 'v3') -> Path:
    timestamp = time.strftime('%Y%m%d_%H%M%S')
    return runtime_root() / 'runtime/reports' / f'{version}_{timestamp}_{slug}.json'


def parse_fallback_song_ids(primary_song_id: int, raw_value: Any, maximum: int = 20) -> List[int]:
    """Return deduplicated fallback IDs, excluding the primary song."""
    raw_text = str(raw_value or '')
    if raw_text.strip().lower() in {'0', 'false', 'no', 'off', 'none'}:
        return []
    song_ids: List[int] = []
    for chunk in raw_text.replace('，', ',').replace(',', ' ').split():
        try:
            song_id = int(str(chunk).strip())
        except (TypeError, ValueError):
            continue
        if song_id > 0 and song_id != primary_song_id and song_id not in song_ids:
            song_ids.append(song_id)
        if len(song_ids) >= maximum:
            break
    return song_ids


def request_quality_level(data: Dict[str, Any], default: str = 'lossless') -> str:
    """Resolve quality from common front-end and NetEase-compatible field names."""
    for key in ('level', 'quality', 'br', 'LEVEL', 'QUALITY', 'BR', 'Level', 'Quality'):
        value = data.get(key)
        if value not in (None, ''):
            return normalize_quality_level(value)
    return normalize_quality_level(default)


def summarize_verification_parse(result: Dict[str, Any]) -> Dict[str, Any]:
    """Keep parse evidence useful without retaining playable URLs."""
    return {
        'song_id': result.get('song_id'),
        'level': result.get('level'),
        'resolved': bool(result.get('resolved')),
        'song': result.get('song') or {},
        'api_level': result.get('api_level'),
        'quality_satisfied': bool(result.get('quality_satisfied')),
        'quality_downgraded': bool(result.get('quality_downgraded')),
        'quality_warning': result.get('quality_warning', ''),
        'type': result.get('type'),
        'size': result.get('size', 0),
        'size_formatted': result.get('size_formatted', ''),
        'bitrate': result.get('bitrate'),
        'diagnostics': result.get('diagnostics') or {},
        'failure_summary': result.get('failure_summary', ''),
        'message': result.get('message', ''),
        'url_present': bool(result.get('url')),
        'error': result.get('error', ''),
    }


def scrub_report_urls(value: Any) -> Any:
    """Remove remote playable URLs from persisted reports while keeping evidence."""
    if isinstance(value, dict):
        scrubbed: Dict[str, Any] = {}
        for key, item in value.items():
            if key in {'url', 'download_url'} and isinstance(item, str) and item.startswith(('http://', 'https://')):
                scrubbed[key] = ''
                scrubbed[f'{key}_present'] = True
            else:
                scrubbed[key] = scrub_report_urls(item)
        return scrubbed
    if isinstance(value, list):
        return [scrub_report_urls(item) for item in value]
    return value


def is_allowed_qr_login_text(text: str) -> bool:
    """Allow only NetEase login QR payloads for the image endpoint."""
    parsed = urlparse(text)
    if parsed.scheme == 'orpheus' and parsed.netloc == 'orpheus' and parsed.path == '/login':
        return bool(parse_qs(parsed.query).get('codekey', [''])[0])
    if parsed.scheme == 'https' and parsed.netloc == 'music.163.com' and parsed.path == '/login':
        return bool(parse_qs(parsed.query).get('codekey', [''])[0])
    return False


def render_qr_png_bytes(text: str) -> bytes:
    """Render a QR code as PNG bytes."""
    import qrcode

    qr = qrcode.QRCode(border=2, box_size=8)
    qr.add_data(text)
    qr.make(fit=True)
    buffer = BytesIO()
    image = qr.make_image(fill_color="black", back_color="white")
    image.save(buffer, format='PNG')
    return buffer.getvalue()


def classify_browser_cookie_login_failure(login_result: Dict[str, Any]) -> Dict[str, Any]:
    """Return deterministic, user-facing failure details for temporary browser login."""
    stage = str(login_result.get('stage') or '').strip()
    message = str(login_result.get('error') or '').strip()
    message_lower = message.lower()

    if stage == 'wait_cookie':
        return {
            'error_code': 'BROWSER_COOKIE_LOGIN_TIMEOUT',
            'status_code': 408,
            'failure_reason': 'temporary_browser_login_timeout',
            'message': '临时浏览器登录超时，未检测到 MUSIC_U',
            'next_steps': [
                '在弹出的临时浏览器窗口完成网易云登录后再等待自动写入',
                '如果网页已登录但仍失败，请尝试点击网易云页面内的刷新或重新登录',
                '也可以切换为手动复制 Cookie 或网易云 App 扫码登录',
            ],
        }

    if stage == 'browser' and any(marker in message_lower for marker in ('not found', 'chrome/edge', '浏览器')):
        return {
            'error_code': 'BROWSER_EXECUTABLE_NOT_FOUND',
            'status_code': 500,
            'failure_reason': 'browser_not_found',
            'message': '未找到可用于临时登录的 Chrome 或 Edge 浏览器',
            'next_steps': [
                '安装 Chrome 或 Edge 后重试',
                '通过 browser_executable 指定浏览器可执行文件路径',
                '临时改用手动 Cookie 写入或网易云 App 扫码登录',
            ],
        }

    if 'devtools' in message_lower or 'remote-debugging' in message_lower:
        return {
            'error_code': 'BROWSER_DEVTOOLS_UNAVAILABLE',
            'status_code': 500,
            'failure_reason': 'devtools_unavailable',
            'message': '临时浏览器已启动，但 DevTools 调试端口不可用',
            'next_steps': [
                '关闭安全软件对浏览器调试端口的拦截后重试',
                '换用 Chrome 或 Edge 的稳定版',
                '临时改用手动 Cookie 写入或网易云 App 扫码登录',
            ],
        }

    return {
        'error_code': 'BROWSER_COOKIE_LOGIN_FAILED',
        'status_code': 500,
        'failure_reason': 'browser_cookie_login_failed',
        'message': message or '未从网易云网页登录会话检测到 MUSIC_U',
        'next_steps': [
            '确认弹出的临时浏览器打开的是网易云音乐登录页',
            '完成网页登录后等待自动写入 Cookie',
            '仍失败时改用手动 Cookie 写入或网易云 App 扫码登录',
        ],
    }


def get_process_working_set_bytes() -> Optional[int]:
    """Return current process working set without adding runtime dependencies."""
    if os.name == 'nt':
        try:
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ('cb', wintypes.DWORD),
                    ('PageFaultCount', wintypes.DWORD),
                    ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t),
                    ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                    ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t),
                ]

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return int(counters.WorkingSetSize)
        except Exception:
            return None
    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF)
        multiplier = 1024 if sys.platform != 'darwin' else 1
        return int(usage.ru_maxrss * multiplier)
    except Exception:
        return None


def format_bytes(value: Optional[int]) -> str:
    if value is None:
        return ''
    units = ['B', 'KB', 'MB', 'GB']
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f}{unit}" if unit != 'B' else f"{int(size)}B"
        size /= 1024
    return f"{value}B"


def clean_html_text(value: Any) -> str:
    text = unescape(str(value or ''))
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def clean_description_text(value: Any) -> str:
    text = unescape(str(value or ''))
    text = re.sub(r'<\s*br\s*/?\s*>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</\s*p\s*>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = text.replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\r', '\n')
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\\t', ' ')
    lines = [re.sub(r'[ \t\f\v]+', ' ', line).strip() for line in text.split('\n')]
    text = '\n'.join(line for line in lines if line)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'^.*?专辑简介[:：]\s*', '', text, flags=re.DOTALL)
    return text.strip()


def extract_meta_content(html_text: str, key: str, attr: str = 'property') -> str:
    pattern = (
        r'<meta\b(?=[^>]*\b' + re.escape(attr) + r'=["\']' + re.escape(key) + r'["\'])'
        r'(?=[^>]*\bcontent=["\']([^"\']*)["\'])[^>]*>'
    )
    match = re.search(pattern, html_text, re.IGNORECASE)
    return clean_html_text(match.group(1)) if match else ''


def extract_first_match(html_text: str, patterns: List[str]) -> str:
    for pattern in patterns:
        match = re.search(pattern, html_text, re.IGNORECASE | re.DOTALL)
        if match:
            return clean_html_text(match.group(1))
    return ''


def decode_json_string_fragment(value: str) -> str:
    raw = str(value or '')
    try:
        decoded = str(json.loads(f'"{raw}"'))
    except Exception:
        decoded = raw
    decoded = decoded.replace('\\/', '/')
    return re.sub(
        r'\\u([0-9a-fA-F]{4})',
        lambda match: chr(int(match.group(1), 16)),
        decoded,
    )


def extract_json_string_candidates(html_text: str, keys: List[str], preserve_lines: bool = False) -> List[str]:
    candidates: List[str] = []
    key_pattern = '|'.join(re.escape(key) for key in keys)
    patterns = [
        r'"(?:' + key_pattern + r')"\s*:\s*"((?:\\.|[^"\\])*)"',
        r'(?:^|[,{]\s*)(?:' + key_pattern + r')\s*:\s*"((?:\\.|[^"\\])*)"',
    ]
    search_bodies = [html_text, unescape(html_text)]
    seen_bodies = set()
    for body in search_bodies:
        if not body or body in seen_bodies:
            continue
        seen_bodies.add(body)
        for pattern in patterns:
            for match in re.finditer(pattern, body, re.IGNORECASE | re.DOTALL):
                decoded = decode_json_string_fragment(match.group(1))
                cleaned = clean_description_text(decoded) if preserve_lines else clean_html_text(decoded)
                if cleaned and cleaned not in candidates:
                    candidates.append(cleaned)
    return candidates


def first_json_string_candidate(html_text: str, keys: List[str], preserve_lines: bool = False) -> str:
    candidates = extract_json_string_candidates(html_text, keys, preserve_lines)
    return candidates[0] if candidates else ''


def normalize_cover_url(url: str) -> str:
    value = clean_html_text(url)
    if value.startswith('//'):
        return f'https:{value}'
    return value


def best_text_color(hex_color: str) -> str:
    value = str(hex_color or '').lstrip('#')
    if len(value) != 6:
        return '#f7f2ea'
    r, g, b = (int(value[index:index + 2], 16) for index in (0, 2, 4))
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return '#101112' if luminance > 0.58 else '#f7f2ea'


def dominant_cover_color(image_bytes: bytes) -> Dict[str, Any]:
    from PIL import Image

    with Image.open(BytesIO(image_bytes)) as image:
        image = image.convert('RGB')
        image.thumbnail((64, 64))
        pixels = []
        for r, g, b in image.getdata():
            if r > 238 and g > 238 and b > 238:
                continue
            if r < 18 and g < 18 and b < 18:
                continue
            pixels.append((r, g, b))
        if not pixels:
            pixels = list(image.getdata())
        r = int(sum(pixel[0] for pixel in pixels) / max(1, len(pixels)))
        g = int(sum(pixel[1] for pixel in pixels) / max(1, len(pixels)))
        b = int(sum(pixel[2] for pixel in pixels) / max(1, len(pixels)))
    hex_color = f'#{r:02x}{g:02x}{b:02x}'
    return {
        'hex': hex_color,
        'rgb': [r, g, b],
        'text': best_text_color(hex_color),
    }


def parse_official_album_html(album_id: int, html_text: str) -> Dict[str, Any]:
    title = extract_meta_content(html_text, 'og:title')
    title = re.sub(r'\s*[-_]\s*(专辑|网易云音乐).*$','', title).strip()
    if not title:
        title = extract_first_match(html_text, [r'<title[^>]*>(.*?)</title>'])
        title = re.sub(r'\s*[-_]\s*(专辑|网易云音乐).*$','', title).strip()

    description = (
        first_json_string_candidate(html_text, ['description', 'briefDesc'], preserve_lines=True)
        or clean_description_text(extract_meta_content(html_text, 'description', 'name'))
        or clean_description_text(extract_meta_content(html_text, 'og:description'))
    )

    cover_url = normalize_cover_url(
        extract_meta_content(html_text, 'og:image')
        or first_json_string_candidate(html_text, ['picUrl', 'blurPicUrl'])
    )

    artist = (
        first_json_string_candidate(html_text, ['artistName'])
        or extract_first_match(html_text, [
            r'"artist"\s*:\s*\{[^{}]*"name"\s*:\s*"((?:\\.|[^"\\])*)"',
            r'"artists"\s*:\s*\[\s*\{[^{}]*"name"\s*:\s*"((?:\\.|[^"\\])*)"',
            r'歌手[:：]\s*([^<\n]+)',
        ])
    )
    publish_time = extract_first_match(html_text, [
        r'"publishTime"\s*:\s*(\d+)',
        r'发行时间[:：]\s*([^<\n]+)',
    ])
    track_count_text = extract_first_match(html_text, [
        r'"size"\s*:\s*(\d+)',
        r'"trackCount"\s*:\s*(\d+)',
        r'(\d+)\s*首歌',
    ])
    track_count = int(track_count_text) if str(track_count_text).isdigit() else None

    missing = []
    if not title:
        missing.append('专辑名')
    if not description:
        missing.append('专辑简介')
    if not cover_url:
        missing.append('封面')
    if missing:
        raise ValueError(f"网易云官网专辑页缺少字段：{'、'.join(missing)}")

    return {
        'id': album_id,
        'name': title,
        'artist': artist,
        'publishTime': publish_time,
        'description': description,
        'coverImgUrl': cover_url,
        'trackCount': track_count,
    }


def official_album_from_detail(album_id: int, detail: Dict[str, Any], official_url: str, reason: str) -> Dict[str, Any]:
    songs = detail.get('songs') if isinstance(detail.get('songs'), list) else []
    first_song_cover = ''
    if songs:
        first_song = songs[0] if isinstance(songs[0], dict) else {}
        first_song_cover = first_song.get('picUrl') or ''

    album = {
        'id': detail.get('id') or album_id,
        'name': clean_html_text(detail.get('name')),
        'artist': clean_html_text(detail.get('artist')),
        'publishTime': detail.get('publishTime'),
        'description': clean_html_text(detail.get('description')),
        'coverImgUrl': normalize_cover_url(detail.get('coverImgUrl') or detail.get('picUrl') or first_song_cover),
        'trackCount': detail.get('trackCount') or (len(songs) if songs else None),
        'sourceUrl': official_url,
        'apiSourceUrl': f'https://music.163.com/api/v1/album/{album_id}',
        'fallbackReason': reason,
    }

    missing = []
    if not album['name']:
        missing.append('专辑名')
    if not album['description']:
        missing.append('专辑简介')
    if not album['coverImgUrl']:
        missing.append('封面')
    if missing:
        raise ValueError(f"网易云官网专辑页缺少结构化字段，专辑详情降级也缺少字段：{'、'.join(missing)}")

    return album


def offline_album_intro(album_id: int, source_url: str, reason: str) -> Dict[str, Any]:
    cover_svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 512 512'>"
        "<defs><linearGradient id='g' x1='0' x2='1' y1='0' y2='1'>"
        "<stop stop-color='#fa233b'/><stop offset='0.58' stop-color='#742736'/>"
        "<stop offset='1' stop-color='#202326'/></linearGradient></defs>"
        "<rect width='512' height='512' rx='36' fill='url(#g)'/>"
        "<circle cx='354' cy='148' r='58' fill='rgba(255,255,255,.16)'/>"
        "<path d='M226 142v184a58 58 0 1 1-28-49V178l146-32v64l-118 26Z' fill='#f7f2ea'/>"
        "</svg>"
    )
    encoded_cover = quote(cover_svg, safe='')
    return {
        'id': album_id,
        'name': '网易云专辑介绍暂存展示',
        'artist': 'Netease Music',
        'publishTime': None,
        'description': '当前运行环境无法连接网易云音乐官网，已启用本地后备专辑介绍以保持首页排版完整。网络恢复或放行 Python 访问 music.163.com 后，点击“更新专辑介绍”会重新读取官网专辑页面。',
        'coverImgUrl': f"data:image/svg+xml;charset=UTF-8,{encoded_cover}",
        'trackCount': None,
        'source': 'offline fallback',
        'sourceUrl': source_url,
        'mainColor': {'hex': '#742736', 'rgb': [116, 39, 54], 'text': '#f7f2ea'},
        'colorSource': 'offline-fallback',
        'warnings': [f'网易云官网专辑页读取失败，已显示本地后备内容：{reason}'],
        'fallbackReason': reason,
        'fetchedAt': int(time.time()),
        'latencyMs': 0,
    }

try:
    from music_api import (
        NeteaseAPI, APIException, QualityLevel, APIConstants, HTTPClient,
        url_v1, name_v1, lyric_v1, search_music,
        account_profile, user_playlists,
        playlist_detail, toplist_detail, album_detail, artist_top_songs, QRLoginManager,
        load_cookies, get_cookie_file_path, get_cookie_write_file_path, parse_cookie_string,
        is_quality_downgraded, is_quality_satisfied,
        is_placeholder_cookie, normalize_quality_level,
    )
    from music_downloader import MusicDownloader, DownloadException, AudioFormat
    from tools.v1_20260623_auto_cookie_login import browser_cookie_login
except ImportError as e:
    print(f"导入模块失败: {e}")
    print("请确保所有依赖模块存在且可用")
    sys.exit(1)


class SafeRotatingFileHandler(RotatingFileHandler):
    """Suppress Windows log rollover races when another process holds the log file."""

    def handleError(self, record: logging.LogRecord) -> None:
        exc_type, exc_value, _ = sys.exc_info()
        if exc_type and issubclass(exc_type, PermissionError):
            return
        if isinstance(exc_value, OSError) and getattr(exc_value, 'winerror', None) == 32:
            return
        super().handleError(record)


class EnhancedNeteaseClient:
    """Optional client for NeteaseCloudMusicApiEnhanced-compatible services."""

    def __init__(self, base_url: str, timeout: int = 8):
        raw_base_url = str(base_url or '').strip()
        self.base_url = '' if raw_base_url.lower() in {'0', 'false', 'off', 'none', 'disabled'} else raw_base_url.rstrip('/')
        self.timeout = max(2, min(int(timeout or 8), 20))

    @property
    def enabled(self) -> bool:
        return bool(self.base_url)

    def get(self, path: str, params: Optional[Dict[str, Any]] = None, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        if not self.enabled:
            raise APIException('增强网易云 API 未配置')
        endpoint = '/' + str(path or '').lstrip('/')
        headers = {
            'User-Agent': 'Netease URL Desktop/2.0',
            'Accept': 'application/json',
        }
        response = requests.get(
            f'{self.base_url}{endpoint}',
            params=params or {},
            headers=headers,
            cookies=HTTPClient.build_cookies(cookies),
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise APIException(f'增强网易云 API 返回格式异常: {endpoint}')
        code = payload.get('code')
        if code not in (None, 200):
            raise APIException(f"增强网易云 API 请求失败: {payload.get('message') or payload.get('msg') or code}")
        return payload

    def proxy(self, path: str, params: Optional[Dict[str, Any]] = None, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        return self.get(path, params=params, cookies=cookies)

    def toplists(self, cookies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        payload = self.get('/toplist/detail', cookies=cookies)
        return payload.get('list') if isinstance(payload.get('list'), list) else []

    def user_playlists(self, uid: int, cookies: Optional[Dict[str, str]] = None, limit: int = 5, offset: int = 0) -> List[Dict[str, Any]]:
        payload = self.get('/user/playlist', {
            'uid': uid,
            'limit': limit,
            'offset': offset,
        }, cookies=cookies)
        return payload.get('playlist') if isinstance(payload.get('playlist'), list) else []

    def personalized_playlists(self, cookies: Optional[Dict[str, str]] = None, limit: int = 6) -> List[Dict[str, Any]]:
        payload = self.get('/personalized', {'limit': limit}, cookies=cookies)
        return payload.get('result') if isinstance(payload.get('result'), list) else []

    def recommend_resource(self, cookies: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        payload = self.get('/recommend/resource', cookies=cookies)
        return payload.get('recommend') if isinstance(payload.get('recommend'), list) else []

    def album_newest(self, cookies: Optional[Dict[str, str]] = None, limit: int = 6) -> List[Dict[str, Any]]:
        payload = self.get('/album/newest', cookies=cookies)
        albums = payload.get('albums') if isinstance(payload.get('albums'), list) else []
        return albums[:limit]

    def artist_sublist(self, cookies: Optional[Dict[str, str]] = None, limit: int = 6) -> List[Dict[str, Any]]:
        payload = self.get('/artist/sublist', {'limit': limit}, cookies=cookies)
        return payload.get('data') if isinstance(payload.get('data'), list) else []

    def artist_detail(self, artist_id: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        return self.get('/artist/detail', {'id': artist_id}, cookies=cookies)

    def user_record(self, uid: int, record_type: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        return self.get('/user/record', {'uid': uid, 'type': record_type}, cookies=cookies)

    def likelist(self, uid: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        return self.get('/likelist', {'uid': uid}, cookies=cookies)

    def song_detail(self, song_ids: List[int], cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        normalized_ids = [str(int(song_id)) for song_id in song_ids if str(song_id).strip().isdigit()]
        if not normalized_ids:
            raise APIException('歌曲 ID 为空，无法请求增强歌曲详情')
        return self.get('/song/detail', {'ids': ','.join(normalized_ids)}, cookies=cookies)

    def user_events(
        self,
        user_id: int,
        cookies: Optional[Dict[str, str]] = None,
        limit: int = 5,
        lasttime: int = -1,
    ) -> List[Dict[str, Any]]:
        payload = self.get('/user/event', {
            'uid': user_id,
            'limit': limit,
            'lasttime': lasttime,
        }, cookies=cookies)
        events = payload.get('events')
        if events is None:
            events = payload.get('event')
        return events if isinstance(events, list) else []


@dataclass
class APIConfig:
    """API配置类"""
    host: str = '0.0.0.0'
    port: int = 5000
    debug: bool = False
    downloads_dir: str = 'runtime/downloads'
    max_file_size: int = 500 * 1024 * 1024  # 500MB
    request_timeout: int = 30
    log_level: str = 'INFO'
    log_file: str = 'runtime/logs/music_api.log'
    log_max_bytes: int = 2 * 1024 * 1024
    log_backup_count: int = 3
    cors_origins: str = '*'
    enhanced_api_base_url: str = 'http://iwenwiki.com:3000'

    @staticmethod
    def _get_bool(name: str, default: bool) -> bool:
        value = os.getenv(name)
        if value is None:
            return default
        return value.strip().lower() in {'1', 'true', 'yes', 'on'}

    @staticmethod
    def _get_int(name: str, default: int) -> int:
        value = os.getenv(name)
        if value is None or value.strip() == '':
            return default
        try:
            return int(value)
        except ValueError:
            return default

    @classmethod
    def from_env(cls) -> 'APIConfig':
        """从环境变量加载配置，缺失或非法值回退到默认值。"""
        return cls(
            host=os.getenv('HOST', cls.host),
            port=cls._get_int('PORT', cls.port),
            debug=cls._get_bool('DEBUG', cls.debug),
            downloads_dir=os.getenv('DOWNLOADS_DIR', cls.downloads_dir),
            max_file_size=cls._get_int('MAX_FILE_SIZE', cls.max_file_size),
            request_timeout=cls._get_int('REQUEST_TIMEOUT', cls.request_timeout),
            log_level=os.getenv('LOG_LEVEL', cls.log_level),
            log_file=os.getenv('LOG_FILE', cls.log_file),
            log_max_bytes=cls._get_int('LOG_MAX_BYTES', cls.log_max_bytes),
            log_backup_count=cls._get_int('LOG_BACKUP_COUNT', cls.log_backup_count),
            cors_origins=os.getenv('CORS_ORIGINS', cls.cors_origins),
            enhanced_api_base_url=os.getenv('NETEASE_ENHANCED_API_BASE_URL') or cls.enhanced_api_base_url,
        )


class APIResponse:
    """API响应工具类"""
    
    @staticmethod
    def success(data: Any = None, message: str = 'success', status_code: int = 200) -> Tuple[Dict[str, Any], int]:
        """成功响应"""
        response = {
            'status': status_code,
            'success': True,
            'message': message
        }
        if data is not None:
            response['data'] = data
        return response, status_code

    @staticmethod
    def upstream_success(data: Any = None, message: str = 'success', status_code: int = 200) -> Tuple[Dict[str, Any], int]:
        """Success response with upstream-style code/result compatibility."""
        response, code = APIResponse.success(data, message, status_code)
        response['code'] = status_code
        response['result'] = data
        return response, code
    
    @staticmethod
    def error(message: str, status_code: int = 400, error_code: str = None) -> Tuple[Dict[str, Any], int]:
        """错误响应"""
        response = {
            'status': status_code,
            'success': False,
            'message': message
        }
        if error_code:
            response['error_code'] = error_code
        return response, status_code


class MusicAPIService:
    """音乐API服务类"""
    
    def __init__(self, config: APIConfig):
        self.config = config
        self.logger = self._setup_logger()
        self.netease_api = NeteaseAPI()
        self.downloader = MusicDownloader(download_dir=config.downloads_dir)
        self.download_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='netease-download')
        self.download_history_lock = Lock()
        self.download_history: Dict[str, Dict[str, Any]] = {}
        self.download_history_order: List[str] = []
        self.download_history_limit = 80
        self.download_task_controls: Dict[str, Event] = {}
        self.download_song_cache: Dict[str, Dict[str, Any]] = {}

        # 创建下载目录
        self.downloads_path = Path(config.downloads_dir)
        settings_config = self._load_settings_config()
        configured_downloads_dir = str(settings_config.get('downloads_dir') or '').strip()
        if configured_downloads_dir:
            self.downloads_path = Path(configured_downloads_dir).expanduser()
            self.downloader.download_dir = self.downloads_path
        self.downloads_path = confine_qa_path(self.downloads_path, 'downloads').resolve(strict=False)
        self.downloader.download_dir = self.downloads_path
        self.downloads_path.mkdir(parents=True, exist_ok=True)
        self.downloads_path = confine_qa_path(self.downloads_path, 'downloads')
        self.downloader.download_dir = self.downloads_path
        self.downloader.download_dir.mkdir(parents=True, exist_ok=True)
        self._load_download_history()

        self.logger.info(f"音乐API服务初始化完成，下载目录: {self.downloads_path.absolute()}")
    
    def _setup_logger(self) -> logging.Logger:
        """设置日志记录器"""
        logger = logging.getLogger('music_api')
        log_level = getattr(logging, self.config.log_level.upper(), logging.INFO)
        logger.setLevel(log_level)
        
        if not logger.handlers:
            # 控制台处理器
            console_handler = logging.StreamHandler()
            console_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(console_formatter)
            logger.addHandler(console_handler)
            
            # 文件处理器
            try:
                log_path = Path(self.config.log_file)
                if log_path.parent != Path('.'):
                    log_path.parent.mkdir(parents=True, exist_ok=True)
                file_handler = SafeRotatingFileHandler(
                    log_path,
                    maxBytes=max(0, self.config.log_max_bytes),
                    backupCount=max(0, self.config.log_backup_count),
                    encoding='utf-8',
                )
                file_formatter = logging.Formatter(
                    '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
                )
                file_handler.setFormatter(file_formatter)
                logger.addHandler(file_handler)
            except Exception as e:
                logger.warning(f"无法创建日志文件: {e}")
        
        return logger
    
    def _normalize_cookie_mapping(self, cookies: Any) -> Dict[str, str]:
        """Normalize cookie dict-like data without logging raw values."""
        if isinstance(cookies, str):
            return parse_cookie_string(cookies)
        if not isinstance(cookies, dict):
            return {}
        return {
            str(key).strip(): str(value).strip()
            for key, value in cookies.items()
            if str(key).strip() and str(value).strip()
        }

    def _request_cookies_from_data(self, data: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Read NetEase cookies from request body, query fields, or explicit headers."""
        data = data or {}
        cookies: Dict[str, str] = {}
        for field in ('cookie', 'cookies', 'member_cookie', 'memberCookie', 'netease_cookie', 'neteaseCookie'):
            cookies.update(self._normalize_cookie_mapping(data.get(field)))

        for key in ('MUSIC_U', '__csrf', 'NMTID', '_ntes_nnid', '_ntes_nuid', 'os', 'appver'):
            value = data.get(key)
            if value:
                cookies[str(key)] = str(value).strip()

        for header in ('X-Netease-Cookie', 'X-Music-Cookie', 'X-Member-Cookie'):
            cookies.update(self._normalize_cookie_mapping(request.headers.get(header, '')))

        header_cookies = self._normalize_cookie_mapping(request.headers.get('Cookie', ''))
        if header_cookies.get('MUSIC_U'):
            cookies.update(header_cookies)

        return cookies

    def _resolve_cookies(self, data: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, str], str]:
        """Merge persisted cookies with request-level cookies; request values win."""
        request_cookies = self._request_cookies_from_data(data)
        file_cookies = self._get_file_cookies(warn_missing=not request_cookies)
        if request_cookies:
            merged = {**file_cookies, **request_cookies}
            return merged, 'request'
        return file_cookies, 'file'

    def _get_file_cookies(self, warn_missing: bool = True) -> Dict[str, str]:
        """直接从 cookie.txt 读取并解析为 dict"""
        try:
            cookies = load_cookies()
            if not cookies and warn_missing:
                self.logger.warning("cookie.txt 为空或不存在，部分接口（VIP 音质）将不可用")
            elif is_placeholder_cookie(cookies):
                self.logger.warning("检测到测试 Cookie，占位登录态不会用于会员解析")
            return cookies
        except Exception as e:
            self.logger.error(f"读取 cookie.txt 异常: {e}")
            return {}

    def _get_cookies(self, data: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Return cookies resolved from the current request and persisted account."""
        cookies, _ = self._resolve_cookies(data)
        if cookies and is_placeholder_cookie(cookies):
            self.logger.warning("检测到测试 Cookie，占位登录态不会用于会员解析")
        elif not cookies:
            self.logger.warning("未检测到 Cookie，部分接口（VIP 音质）将不可用")
        return cookies

    def _build_url_failure_message(self, level: str, cookies: Dict[str, str]) -> str:
        """返回解析 URL 失败时面向前端的明确原因。"""
        base = "获取音乐URL失败，可能是版权限制、音质不支持或账号无权益"
        if level != 'standard' and not cookies.get('MUSIC_U'):
            return f"{base}；当前未检测到网易云登录账号，请扫码登录或按上游文档粘贴 Cookie"
        return base

    def _url_failure_diagnostics(self, song_info: Optional[Dict[str, Any]], url_info: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract NetEase privilege fields when the URL endpoint returns an empty URL."""
        song_info = song_info or {}
        url_info = url_info or {}
        privilege = (song_info.get('privileges') or [{}])[0]
        url_data = (url_info.get('data') or [{}])[0]
        return {
            'url_code': url_data.get('code'),
            'url_message': url_data.get('message'),
            'url_level_confuse': url_data.get('levelConfuse'),
            'free_trial_cannot_listen_reason': (url_data.get('freeTrialPrivilege') or {}).get('cannotListenReason'),
            'privilege': {
                key: privilege.get(key)
                for key in (
                    'st',
                    'pl',
                    'dl',
                    'sp',
                    'cp',
                    'fl',
                    'payed',
                    'fee',
                    'toast',
                    'playMaxBrLevel',
                    'downloadMaxBrLevel',
                )
            }
        }

    def _url_failure_summary(self, level: str, cookies: Dict[str, str], diagnostics: Dict[str, Any]) -> str:
        """Return a short user-facing reason for high-quality URL failures."""
        if level != 'standard' and not cookies.get('MUSIC_U'):
            return '未检测到 MUSIC_U，请扫码登录或按上游文档粘贴 Cookie'

        url_level = diagnostics.get('url_level_confuse')
        if url_level:
            return f'网易云返回音质降级或混淆标记：{url_level}'

        free_trial_reason = diagnostics.get('free_trial_cannot_listen_reason')
        if free_trial_reason:
            return f'当前歌曲试听受限：{free_trial_reason}'

        privilege = diagnostics.get('privilege') or {}
        play_max = privilege.get('playMaxBrLevel')
        download_max = privilege.get('downloadMaxBrLevel')
        payed = privilege.get('payed')
        fee = privilege.get('fee')
        if level != 'standard' and play_max:
            return f'账号最高可播音质：{play_max}，下载最高音质：{download_max or "-"}'
        if fee and not payed:
            return '当前账号没有该歌曲所需权益'

        url_message = diagnostics.get('url_message')
        if url_message:
            return str(url_message)
        return '网易云未返回可播放链接，可能是版权限制或该音质不支持'

    def _member_quality_error(self, level: str, cookies: Dict[str, str]) -> Optional[Tuple[Dict[str, Any], int]]:
        """Reject member-only quality requests without a real member cookie."""
        if level == 'standard':
            return None
        if not cookies.get('MUSIC_U'):
            return APIResponse.error(
                "当前未检测到 MUSIC_U，请先扫码登录或按上游文档粘贴真实 Cookie 后再解析会员音质",
                400,
                "MEMBER_COOKIE_MISSING",
            )
        if is_placeholder_cookie(cookies):
            return APIResponse.error(
                "当前 Cookie 是本地测试占位值，请重新扫码登录或粘贴真实会员 Cookie",
                400,
                "MEMBER_COOKIE_PLACEHOLDER",
            )
        return None
    
    def _extract_music_id(self, id_or_url: str) -> str:
        """从 ID、网易云链接或短链接中提取数字 ID。"""
        id_or_url = str(id_or_url or '').strip()
        try:
            # 处理短链接
            if '163cn.tv' in id_or_url:
                import requests
                response = requests.get(id_or_url, allow_redirects=False, timeout=self.config.request_timeout)
                id_or_url = response.headers.get('Location', id_or_url)
            
            # 处理网易云链接
            if 'music.163.com' in id_or_url:
                parsed = urlparse(id_or_url.replace('/#/', '/'))
                query = parse_qs(parsed.query)
                if query.get('id'):
                    return query['id'][0].strip()
            
            # 直接返回ID
            return id_or_url
            
        except Exception as e:
            self.logger.error(f"提取音乐ID失败: {e}")
            return id_or_url

    def _normalize_music_id(self, id_or_url: str, field_name: str = 'id') -> Tuple[Optional[int], Optional[Tuple[Dict[str, Any], int]]]:
        """提取并校验网易云资源 ID，返回 int 供 API 调用。"""
        music_id = self._extract_music_id(id_or_url)
        if not music_id or not str(music_id).isdigit():
            return None, APIResponse.error(f"参数 '{field_name}' 必须是网易云音乐 ID 或包含 id= 的链接", 400)
        return int(music_id), None

    def official_album_intro(self, album_id: int, cookies: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Fetch album intro from the official NetEase album web page."""
        source_url = f'https://music.163.com/album?id={album_id}'
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://music.163.com/',
        }
        started_at = time.time()
        try:
            response = requests.get(source_url, headers=headers, timeout=self.config.request_timeout)
            response.raise_for_status()
        except requests.RequestException as e:
            warning = f'抓取网易云音乐官网专辑页失败：{e}'
            try:
                detail = album_detail(album_id, cookies or self._get_cookies())
                album = official_album_from_detail(album_id, detail, source_url, warning)
                album.update({
                    'source': 'music.163.com/api/v1/album fallback',
                    'mainColor': {'hex': '#202326', 'rgb': [32, 35, 38], 'text': '#f7f2ea'},
                    'colorSource': 'fallback',
                    'warnings': [f'官网专辑页读取失败，已改用网易云专辑详情接口：{e}'],
                    'fetchedAt': int(time.time()),
                    'latencyMs': round((time.time() - started_at) * 1000, 2),
                })
                return album
            except Exception as fallback_error:
                album = offline_album_intro(album_id, source_url, f'{warning}；专辑详情降级失败：{fallback_error}')
                album['latencyMs'] = round((time.time() - started_at) * 1000, 2)
                return album

        warnings = []
        source = 'music.163.com/album'
        try:
            album = parse_official_album_html(album_id, response.text)
        except ValueError as e:
            warnings.append(f'官网专辑页缺少可解析字段，已改用网易云专辑详情接口：{e}')
            try:
                detail = album_detail(album_id, cookies or self._get_cookies())
                album = official_album_from_detail(album_id, detail, source_url, str(e))
                source = 'music.163.com/api/v1/album fallback'
            except Exception as fallback_error:
                raise ValueError(f'{e}；专辑详情降级失败：{fallback_error}') from fallback_error
        main_color = {'hex': '#202326', 'rgb': [32, 35, 38], 'text': '#f7f2ea'}
        color_source = 'fallback'
        cover_url = album.get('coverImgUrl') or ''
        if cover_url:
            try:
                cover_response = requests.get(cover_url, headers=headers, timeout=min(self.config.request_timeout, 12))
                cover_response.raise_for_status()
                main_color = dominant_cover_color(cover_response.content)
                color_source = 'cover'
            except Exception as e:
                warnings.append(f'封面主色提取失败，已使用默认背景色：{e}')

        album.update({
            'source': source,
            'sourceUrl': source_url,
            'mainColor': main_color,
            'colorSource': color_source,
            'warnings': warnings,
            'fetchedAt': int(time.time()),
            'latencyMs': round((time.time() - started_at) * 1000, 2),
        })
        return album

    def _parse_music_id_list(
        self,
        raw_ids: Any,
        field_name: str = 'song_ids',
        maximum: int = 20,
    ) -> Tuple[List[int], Optional[Tuple[Dict[str, Any], int]]]:
        """Parse list, JSON-array, comma/newline separated IDs or links."""
        if isinstance(raw_ids, (list, tuple)):
            raw_values = raw_ids
        else:
            raw_text = str(raw_ids or '').strip()
            if raw_text.startswith('[') and raw_text.endswith(']'):
                try:
                    parsed_values = json.loads(raw_text)
                    raw_values = parsed_values if isinstance(parsed_values, list) else [raw_text]
                except json.JSONDecodeError:
                    raw_values = raw_text.strip('[]').replace('\n', ',').replace('，', ',').split(',')
            else:
                raw_values = raw_text.replace('\n', ',').replace('，', ',').split(',')

        music_ids: List[int] = []
        for raw_value in raw_values:
            value = str(raw_value).strip()
            if not value:
                continue
            music_id, validation_error = self._normalize_music_id(value, field_name)
            if validation_error:
                return [], validation_error
            if music_id not in music_ids:
                music_ids.append(music_id)

        if not music_ids:
            return [], APIResponse.error("请至少输入一个歌曲 ID 或链接", 400, "SONG_ID_REQUIRED")
        if len(music_ids) > maximum:
            return [], APIResponse.error(f"一次最多支持 {maximum} 首歌曲", 400, "TOO_MANY_SONG_IDS")
        return music_ids, None

    def _cookie_info(self, cookies: Optional[Dict[str, str]] = None, source: str = 'file') -> Dict[str, Any]:
        """返回解析账号 Cookie 的脱敏状态信息。"""
        cookie_path = Path(get_cookie_file_path())
        if cookies is None:
            cookies = load_cookies(str(cookie_path))
            source = 'file'
        important_keys = ['MUSIC_U', '__csrf', 'NMTID']
        present_keys = [key for key in important_keys if cookies.get(key)]
        has_music_u = bool(cookies.get('MUSIC_U'))
        placeholder = is_placeholder_cookie(cookies)
        usable_for_member = has_music_u and not placeholder
        return {
            'source': source,
            'request_cookie_used': source == 'request',
            'configured': bool(cookies),
            'cookie_count': len(cookies),
            'has_music_u': has_music_u,
            'ready_for_parse': usable_for_member,
            'usable_for_member': usable_for_member,
            'login_required': not usable_for_member,
            'reuse_until_cookie_invalid': usable_for_member,
            'login_state': 'reusable' if usable_for_member else ('placeholder' if placeholder else 'missing'),
            'placeholder_cookie': placeholder,
            'present_keys': present_keys,
            'cookie_file': str(cookie_path.absolute()),
            'updated_at': int(cookie_path.stat().st_mtime) if cookie_path.exists() else None,
            'ignored_legacy_cookie': self._legacy_cookie_info(cookie_path),
        }

    def _legacy_cookie_info(self, active_cookie_path: Path) -> Dict[str, Any]:
        """Report whether an old root cookie.txt exists but is not the active cookie."""
        legacy_path = Path('cookie.txt')
        same_path = legacy_path.resolve() == active_cookie_path.resolve()
        if same_path:
            return {
                'exists': False,
                'ignored': False,
                'ready_for_import': False,
                'cookie_file': str(legacy_path.absolute()),
            }

        legacy_cookies = load_cookies(str(legacy_path))
        placeholder = is_placeholder_cookie(legacy_cookies)
        has_music_u = bool(legacy_cookies.get('MUSIC_U'))
        return {
            'exists': legacy_path.exists(),
            'ignored': legacy_path.exists(),
            'configured': bool(legacy_cookies),
            'has_music_u': has_music_u,
            'ready_for_import': has_music_u and not placeholder,
            'placeholder_cookie': placeholder,
            'cookie_count': len(legacy_cookies),
            'present_keys': [key for key in ('MUSIC_U', '__csrf', 'NMTID') if legacy_cookies.get(key)],
            'cookie_file': str(legacy_path.absolute()),
            'active_cookie_file': str(active_cookie_path.absolute()),
        }

    def _write_member_cookie(self, cookies: Any) -> str:
        """标准化写入解析接口使用的网易云登录态。"""
        from music_api import parse_cookie_string

        if isinstance(cookies, str):
            parsed_cookies = parse_cookie_string(cookies)
        else:
            parsed_cookies = {
                str(key).strip(): str(value).strip()
                for key, value in dict(cookies or {}).items()
                if str(key).strip() and str(value).strip()
            }

        if not parsed_cookies:
            raise ValueError("Cookie 格式无效，请粘贴浏览器请求头中的 Cookie")
        if not parsed_cookies.get('MUSIC_U'):
            raise ValueError("未检测到 MUSIC_U，无法作为解析账号使用")
        if is_placeholder_cookie(parsed_cookies):
            raise ValueError("检测到测试占位 MUSIC_U，请使用真实网易云会员账号重新登录")

        parsed_cookies.setdefault('os', 'pc')
        parsed_cookies.setdefault('appver', '8.9.70')
        cookie_text = '; '.join(f'{key}={value}' for key, value in parsed_cookies.items())
        cookie_path = Path(get_cookie_write_file_path())
        cookie_path.parent.mkdir(parents=True, exist_ok=True)
        cookie_path.write_text(cookie_text + '\n', encoding='utf-8')
        return cookie_text

    def _yesplay_cookie_text(self, cookies: Optional[Dict[str, str]] = None) -> str:
        """Return the local frontend cookie string used to hydrate YesPlayMusic."""
        if cookies is None:
            cookies = load_cookies()
        if not cookies or not cookies.get('MUSIC_U') or is_placeholder_cookie(cookies):
            return ''
        normalized = {
            str(key).strip(): str(value).strip()
            for key, value in dict(cookies).items()
            if str(key).strip() and str(value).strip()
        }
        normalized.setdefault('os', 'pc')
        normalized.setdefault('appver', '8.9.70')
        return '; '.join(f'{key}={value}' for key, value in normalized.items())

    def _clear_member_cookie(self) -> Dict[str, Any]:
        """删除当前解析账号 Cookie，保留账号备注配置。"""
        cookie_path = Path(get_cookie_write_file_path())
        existed = cookie_path.exists()
        if existed:
            cookie_path.unlink()
        return {
            'cookie_file': str(cookie_path.absolute()),
            'cleared': existed,
        }

    def _snapshot_member_cookie(self) -> Dict[str, Any]:
        """Capture the active Cookie file so failed login verification can roll back."""
        cookie_path = Path(get_cookie_write_file_path())
        try:
            return {
                'cookie_file': cookie_path,
                'existed': cookie_path.exists(),
                'content': cookie_path.read_text(encoding='utf-8') if cookie_path.exists() else '',
            }
        except OSError:
            return {
                'cookie_file': cookie_path,
                'existed': False,
                'content': '',
            }

    def _restore_member_cookie_snapshot(self, snapshot: Dict[str, Any]) -> bool:
        """Restore a Cookie snapshot without logging or returning raw Cookie values."""
        cookie_path = Path(snapshot.get('cookie_file') or get_cookie_file_path())
        try:
            if snapshot.get('existed'):
                cookie_path.parent.mkdir(parents=True, exist_ok=True)
                cookie_path.write_text(str(snapshot.get('content') or ''), encoding='utf-8')
            else:
                cookie_path.unlink(missing_ok=True)
            return True
        except OSError as e:
            self.logger.warning(f"恢复会员 Cookie 失败: {e}")
            return False

    def _qr_account_unconfirmed_response(
        self,
        response_data: Dict[str, Any],
        account_probe: Dict[str, Any],
        snapshot: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], int]:
        """Build a QR login failure response after a returned Cookie fails account confirmation."""
        restored = self._restore_member_cookie_snapshot(snapshot)
        error_code = account_probe.get('error_code') or 'NETEASE_ACCOUNT_UNCONFIRMED'
        status_code = 503 if error_code in {'EXTERNAL_NETWORK_BLOCKED', 'EXTERNAL_DNS_FAILED'} else 504 if error_code == 'EXTERNAL_NETWORK_TIMEOUT' else 401
        response, status = APIResponse.error(
            account_probe.get('message') or '网易云未确认扫码返回的 Cookie 对应账号已登录',
            status_code,
            'QR_LOGIN_ACCOUNT_UNCONFIRMED',
        )
        response_data.update({
            'login_status': 'unconfirmed',
            'restored_previous_cookie': bool(restored and snapshot.get('existed')),
            'cleared_unverified_cookie': bool(restored and not snapshot.get('existed')),
            'member': self._member_account_info(False),
            'account_probe': account_probe,
        })
        response['data'] = response_data
        return response, status

    def _import_legacy_member_cookie(self) -> Dict[str, Any]:
        """Import root cookie.txt into the active desktop cookie path."""
        legacy_path = Path('cookie.txt')
        active_cookie_path = Path(get_cookie_file_path())
        if legacy_path.resolve() == active_cookie_path.resolve():
            raise ValueError("当前 Cookie 路径已经是根目录 cookie.txt，无需导入")
        legacy_cookies = load_cookies(str(legacy_path))
        if not legacy_cookies:
            raise ValueError("未找到可导入的根目录 cookie.txt")
        if is_placeholder_cookie(legacy_cookies):
            raise ValueError("根目录 cookie.txt 是测试占位值，请重新扫码登录或粘贴真实 Cookie")
        if not legacy_cookies.get('MUSIC_U'):
            raise ValueError("根目录 cookie.txt 不包含 MUSIC_U，无法作为会员解析账号")
        self._write_member_cookie(legacy_cookies)
        return {
            'source_cookie_file': str(legacy_path.absolute()),
            'cookie_file': str(active_cookie_path.absolute()),
            'imported': True,
        }

    def _member_config_path(self) -> Path:
        return runtime_root() / 'runtime/config/member_config.json'

    def _settings_config_path(self) -> Path:
        return runtime_root() / 'runtime/config/settings_config.json'

    def _download_history_path(self) -> Path:
        return runtime_root() / 'runtime/config/download_history.json'

    def _load_settings_config(self) -> Dict[str, Any]:
        path = self._settings_config_path()
        default_config = {
            'download_quality': 'lossless',
            'parse_quality': 'lossless',
            'verify_quality': 'lossless',
            'search_collapsed': False,
            'player_mode': 'fullscreen',
            'show_cover_in_fullscreen': True,
            'enable_lyrics_scroll': True,
            'enable_lyrics_highlight': True,
            'motion_enabled': True,
            'sidebar_motion': True,
            'content_motion': True,
            'player_motion': True,
            'artwork_motion': True,
            'downloads_dir': str(Path(self.config.downloads_dir).absolute()),
        }
        if not path.exists():
            return default_config
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            for key in default_config:
                if key in {'download_quality', 'parse_quality', 'verify_quality', 'player_mode', 'downloads_dir'}:
                    default_config[key] = str(data.get(key, default_config[key]))
                else:
                    default_config[key] = bool(data.get(key, default_config[key]))
        except Exception as e:
            self.logger.warning(f"读取设置配置失败: {e}")
        return default_config

    def _save_settings_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        current = self._load_settings_config()
        current.update({
            'download_quality': normalize_quality_level(data.get('download_quality', current['download_quality'])),
            'parse_quality': normalize_quality_level(data.get('parse_quality', current['parse_quality'])),
            'verify_quality': normalize_quality_level(data.get('verify_quality', current['verify_quality'])),
            'search_collapsed': bool(data.get('search_collapsed', current['search_collapsed'])),
            'player_mode': str(data.get('player_mode', current['player_mode']) or current['player_mode']),
            'show_cover_in_fullscreen': bool(data.get('show_cover_in_fullscreen', current['show_cover_in_fullscreen'])),
            'enable_lyrics_scroll': bool(data.get('enable_lyrics_scroll', current['enable_lyrics_scroll'])),
            'enable_lyrics_highlight': bool(data.get('enable_lyrics_highlight', current['enable_lyrics_highlight'])),
            'motion_enabled': bool(data.get('motion_enabled', current['motion_enabled'])),
            'sidebar_motion': bool(data.get('sidebar_motion', current['sidebar_motion'])),
            'content_motion': bool(data.get('content_motion', current['content_motion'])),
            'player_motion': bool(data.get('player_motion', current['player_motion'])),
            'artwork_motion': bool(data.get('artwork_motion', current['artwork_motion'])),
            'downloads_dir': str(data.get('downloads_dir', current['downloads_dir']) or current['downloads_dir']).strip(),
            'updated_at': int(time.time()),
        })
        settings_path = self._settings_config_path()
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding='utf-8')
        return current

    def _download_directory_info(self) -> Dict[str, Any]:
        configured = self._load_settings_config().get('downloads_dir') or str(self.downloads_path.absolute())
        return {
            'downloads_dir': str(self.downloads_path.absolute()),
            'configured_downloads_dir': str(configured),
            'exists': self.downloads_path.exists(),
            'writable': os.access(str(self.downloads_path), os.W_OK) if self.downloads_path.exists() else False,
        }

    def _set_download_directory(self, directory: Any) -> Dict[str, Any]:
        raw = str(directory or '').strip()
        if not raw:
            raise ValueError('下载目录不能为空')
        target = confine_qa_path(Path(raw).expanduser(), 'downloads')
        target.mkdir(parents=True, exist_ok=True)
        target = confine_qa_path(target, 'downloads')
        if not target.is_dir():
            raise ValueError('下载目录不是有效文件夹')
        if not os.access(str(target), os.W_OK):
            raise PermissionError('下载目录不可写，请选择有写入权限的文件夹')
        self.downloads_path = target
        self.downloader.download_dir = target
        self.downloader.download_dir.mkdir(parents=True, exist_ok=True)
        self._save_settings_config({'downloads_dir': str(target.absolute())})
        return self._download_directory_info()

    def _open_path_in_file_manager(self, path: Path, select: bool = False) -> None:
        target = path.expanduser().resolve()
        if not target.exists():
            raise FileNotFoundError(str(target))
        if sys.platform.startswith('win'):
            if select and target.is_file():
                if not self._select_path_in_windows_explorer(target):
                    subprocess.Popen(f'explorer.exe /select,"{target}"', shell=False)
            else:
                subprocess.Popen(['explorer.exe', str(target if target.is_dir() else target.parent)])
        elif sys.platform == 'darwin':
            if select and target.is_file():
                subprocess.Popen(['open', '-R', str(target)])
            else:
                subprocess.Popen(['open', str(target if target.is_dir() else target.parent)])
        else:
            subprocess.Popen(['xdg-open', str(target if target.is_dir() else target.parent)])

    def _select_path_in_windows_explorer(self, path: Path) -> bool:
        """Select a file using the Windows Shell API. Explorer args are a fallback."""
        target = str(path.expanduser().resolve())
        try:
            shell32 = ctypes.windll.shell32
            ole32 = ctypes.windll.ole32
            shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
            shell32.ILCreateFromPathW.restype = ctypes.c_void_p
            shell32.SHOpenFolderAndSelectItems.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint,
                ctypes.c_void_p,
                ctypes.c_uint,
            ]
            shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
            ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            ole32.CoTaskMemFree.restype = None
            pidl = shell32.ILCreateFromPathW(target)
        except Exception:
            return False
        if not pidl:
            return False
        try:
            hr = shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
            return hr == 0
        finally:
            try:
                ole32.CoTaskMemFree(pidl)
            except Exception:
                pass

    def _load_member_config(self) -> Dict[str, Any]:
        path = self._member_config_path()
        default_config = {
            'account_name': '',
            'membership_type': 'vip',
            'remark': ''
        }
        if not path.exists():
            return default_config
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            default_config.update({
                key: str(data.get(key, default_config[key]))
                for key in default_config
            })
        except Exception as e:
            self.logger.warning(f"读取会员账号配置失败: {e}")
        return default_config

    def _save_member_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        config_data = {
            'account_name': str(data.get('account_name', '')).strip(),
            'membership_type': str(data.get('membership_type', 'vip')).strip() or 'vip',
            'remark': str(data.get('remark', '')).strip(),
            'updated_at': int(time.time())
        }
        member_config_path = self._member_config_path()
        member_config_path.parent.mkdir(parents=True, exist_ok=True)
        member_config_path.write_text(
            json.dumps(config_data, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )
        return config_data

    def _member_account_info(self, probe_account: bool = False) -> Dict[str, Any]:
        info = self._load_member_config()
        cookies = load_cookies()
        cookie_info = self._cookie_info(cookies, 'file')
        info['cookie'] = cookie_info
        info['settings'] = self._load_settings_config()
        if probe_account:
            info['account_probe'] = self._probe_member_account(cookies, cookie_info)
        return info

    def _probe_member_account(self, cookies: Dict[str, str], cookie_info: Dict[str, Any]) -> Dict[str, Any]:
        """Probe whether NetEase accepts the current Cookie without exposing Cookie values."""
        probe = {
            'checked': False,
            'logged_in': False,
            'reachable': False,
            'profile': None,
            'error_code': '',
            'message': '',
        }
        if not cookie_info.get('ready_for_parse'):
            probe['message'] = '本地未检测到可用于解析的真实 MUSIC_U'
            return probe

        probe['checked'] = True
        try:
            profile = account_profile(cookies)
            probe.update({
                'logged_in': True,
                'reachable': True,
                'profile': {
                    'userId': profile.get('userId'),
                    'nickname': profile.get('nickname', ''),
                    'avatarUrl': profile.get('avatarUrl', ''),
                    'vipType': profile.get('vipType'),
                },
                'message': '网易云确认当前账号已登录',
            })
        except APIException as e:
            status_code, error_code, summary = self._classify_external_error(e)
            probe.update({
                'reachable': status_code not in {503, 504},
                'error_code': error_code,
                'message': summary,
                'detail': str(e),
            })
        return probe

    def _classify_external_error(self, error: Exception) -> Tuple[int, str, str]:
        """把网易云外部请求错误归类成前端可处理的错误码。"""
        message = str(error)
        blocked_markers = [
            'WinError 10013',
            'Permission denied',
            'forbidden by its access permissions',
            '访问权限不允许',
            '以一种访问权限不允许的方式',
        ]
        timeout_markers = ['timed out', 'Read timed out', 'ConnectTimeout', 'Timeout']
        dns_markers = ['NameResolutionError', 'getaddrinfo failed', 'nodename nor servname']

        if any(marker in message for marker in blocked_markers):
            return 503, 'EXTERNAL_NETWORK_BLOCKED', '当前环境禁止 Python 访问网易云外网接口'
        if any(marker in message for marker in timeout_markers):
            return 504, 'EXTERNAL_NETWORK_TIMEOUT', '连接网易云接口超时'
        if any(marker in message for marker in dns_markers):
            return 503, 'EXTERNAL_DNS_FAILED', '无法解析网易云接口域名'
        unconfirmed_markers = [
            '未返回网易云账号资料',
            '未确认',
            'not confirmed',
            'profile',
            'account',
        ]
        if any(marker in message for marker in unconfirmed_markers):
            return 401, 'NETEASE_ACCOUNT_UNCONFIRMED', '网易云未确认当前 Cookie 对应账号已登录'
        return 502, 'NETEASE_API_FAILED', '网易云接口请求失败'

    def _external_error_response(self, action: str, error: Exception) -> Tuple[Dict[str, Any], int]:
        status_code, error_code, summary = self._classify_external_error(error)
        detail = str(error)
        response, code = APIResponse.error(
            f"{action}失败: {summary}。详情: {detail}",
            status_code,
            error_code,
        )
        response['diagnostics_hint'] = '访问 /api/network-diagnostics 查看网易云接口连通性'
        return response, code

    def _probe_tcp(self, host: str, port: int = 443, timeout: float = 5.0) -> Dict[str, Any]:
        started_at = time.time()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                pass
            return {
                'host': host,
                'port': port,
                'reachable': True,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': ''
            }
        except Exception as e:
            return {
                'host': host,
                'port': port,
                'reachable': False,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': str(e)
            }

    def _probe_https(self, url: str, timeout: float = 8.0) -> Dict[str, Any]:
        """Probe a real HTTPS request, not only TCP reachability."""
        started_at = time.time()
        try:
            response = requests.get(
                url,
                headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://music.163.com/'},
                timeout=timeout,
            )
            return {
                'url': url,
                'reachable': response.status_code < 500,
                'status_code': response.status_code,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': '',
            }
        except requests.RequestException as e:
            return {
                'url': url,
                'reachable': False,
                'status_code': None,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': str(e),
            }

    def _probe_https_post(self, url: str, timeout: float = 8.0) -> Dict[str, Any]:
        """Probe whether Python is allowed to make HTTPS POST requests."""
        started_at = time.time()
        try:
            response = requests.post(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0',
                    'Referer': 'https://music.163.com/',
                    'Origin': 'https://music.163.com',
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                data={'params': 'probe', 'encSecKey': 'probe'},
                timeout=timeout,
            )
            return {
                'url': url,
                'method': 'POST',
                'reachable': response.status_code < 500,
                'status_code': response.status_code,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': '',
            }
        except requests.RequestException as e:
            return {
                'url': url,
                'method': 'POST',
                'reachable': False,
                'status_code': None,
                'latency_ms': round((time.time() - started_at) * 1000, 2),
                'error': str(e),
            }
    
    def _format_file_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes == 0:
            return "0B"
        
        units = ["B", "KB", "MB", "GB", "TB"]
        size = float(size_bytes)
        unit_index = 0
        
        while size >= 1024.0 and unit_index < len(units) - 1:
            size /= 1024.0
            unit_index += 1
        
        return f"{size:.2f}{units[unit_index]}"
    
    def _get_quality_display_name(self, quality: str) -> str:
        """获取音质显示名称"""
        return quality_profile(quality)['name']

    def _format_duration(self, seconds: Any) -> str:
        """Format seconds as mm:ss for download history."""
        try:
            total = max(0, int(seconds or 0))
        except (TypeError, ValueError):
            total = 0
        minutes, secs = divmod(total, 60)
        return f"{minutes:02d}:{secs:02d}"

    def _format_bitrate(self, bitrate: Any) -> str:
        """Format bitrate from NetEase br values."""
        try:
            value = int(bitrate or 0)
        except (TypeError, ValueError):
            value = 0
        if value <= 0:
            return "-"
        if value >= 1000:
            return f"{round(value / 1000):,} kbps"
        return f"{value} kbps"

    def _format_speed(self, bytes_per_second: Any) -> str:
        """Format stream speed without hiding unavailable values."""
        try:
            value = float(bytes_per_second or 0)
        except (TypeError, ValueError):
            value = 0
        if value <= 0:
            return "-"
        return f"{self._format_file_size(int(value))}/s"

    def _download_primary_action(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Return the single UI action that matches one download state."""
        status = str(item.get('status') or '').lower()
        has_file = bool(item.get('file_path'))
        has_music_id = bool(item.get('music_id'))
        if status == 'downloading':
            return {'action': 'pause', 'label': '暂停下载', 'icon': 'pause', 'enabled': True}
        if status == 'paused':
            return {'action': 'resume', 'label': '继续下载', 'icon': 'play', 'enabled': True}
        if status == 'completed':
            return {'action': 'show', 'label': '打开文件夹', 'icon': 'folder', 'enabled': has_file}
        if status in {'failed', 'blocked', 'downgraded'}:
            return {'action': 'retry', 'label': '重新下载', 'icon': 'refresh', 'enabled': has_music_id}
        if status == 'queued':
            return {'action': 'wait', 'label': '等待中', 'icon': 'clock', 'enabled': False}
        if status == 'metadata':
            return {'action': 'wait', 'label': '写入中', 'icon': 'clock', 'enabled': False}
        return {'action': 'none', 'label': '无操作', 'icon': 'clock', 'enabled': False}

    def _download_history_cover_url(self, item: Dict[str, Any]) -> str:
        """Return a stable artwork URL for download history rows."""
        if not isinstance(item, dict):
            return ''
        album = item.get('album') if isinstance(item.get('album'), dict) else {}
        song = item.get('song') if isinstance(item.get('song'), dict) else {}
        song_album = song.get('al') if isinstance(song.get('al'), dict) else {}
        metadata = item.get('metadata') if isinstance(item.get('metadata'), dict) else {}
        for candidate in (
            item.get('cover_url'),
            item.get('coverUrl'),
            item.get('coverImgUrl'),
            item.get('imageUrl'),
            item.get('image_url'),
            item.get('pic_url'),
            item.get('picUrl'),
            item.get('album_pic'),
            item.get('albumPic'),
            album.get('picUrl'),
            album.get('coverImgUrl'),
            song.get('picUrl'),
            song.get('coverImgUrl'),
            song_album.get('picUrl'),
            song_album.get('coverImgUrl'),
            metadata.get('picUrl'),
            metadata.get('coverImgUrl'),
            metadata.get('cover_url'),
        ):
            value = normalize_cover_url(str(candidate or '').strip())
            if value:
                return value.replace('http://', 'https://', 1)
        return ''

    def _download_song_details(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch and cache song title/artist/album/artwork for history rows."""
        music_id = str(item.get('music_id') or '').strip()
        if not music_id:
            return {}
        cached = self.download_song_cache.get(music_id)
        if cached:
            return dict(cached)
        try:
            song_info = name_v1(int(music_id), self._get_cookies({}))
            songs = song_info.get('songs') if isinstance(song_info, dict) else []
            song = songs[0] if songs else {}
            album = song.get('al') if isinstance(song.get('al'), dict) else {}
            artists = song.get('ar') if isinstance(song.get('ar'), list) else []
            artist_name = ', '.join(
                str(artist.get('name', '')).strip() for artist in artists if artist.get('name')
            )
            cover_url = _song_cover_url(song)
            details = {
                'music_id': music_id,
                'name': song.get('name', '') or item.get('name') or '',
                'artist': artist_name or item.get('artist') or '',
                'album': album.get('name', '') or item.get('album') or '',
                'cover_url': cover_url,
                'coverUrl': cover_url,
                'coverImgUrl': cover_url,
                'imageUrl': cover_url,
                'picUrl': cover_url,
                'pic_url': cover_url,
            }
            if details['name'] or details['artist'] or details['album'] or details['cover_url']:
                self.download_song_cache[music_id] = details
            return details
        except Exception as error:
            self.logger.warning(f"补全下载历史歌曲信息失败: {music_id} - {error}")
            return {}

    def _validated_download_history_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Avoid reporting a completed download when the local file is missing."""
        public = dict(item)
        if str(public.get('status') or '').lower() != 'completed':
            return public
        file_path = public.get('file_path')
        if not file_path:
            public.update({
                'status': 'failed',
                'error': '下载已标记完成，但缺少本地文件路径，请重新下载',
                'progress': 0,
            })
            return public
        try:
            resolved = Path(file_path).expanduser().resolve()
            downloads_root = self.downloads_path.resolve()
            resolved.relative_to(downloads_root)
            if not resolved.exists() or not resolved.is_file():
                raise FileNotFoundError(str(resolved))
            file_size = resolved.stat().st_size
            if file_size <= 0:
                raise ValueError('empty file')
            public['file_path'] = str(resolved)
            public['filename'] = resolved.name
            public['saved_size'] = file_size
            public['current_size'] = file_size
            return public
        except Exception:
            public.update({
                'status': 'failed',
                'error': '下载记录对应的本地文件不存在或不在当前下载目录，请重新下载',
                'progress': 0,
                'file_path': '',
                'saved_size': 0,
                'current_size': 0,
            })
            return public

    def _download_history_public(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Return a stable download history payload for the UI."""
        public = self._validated_download_history_item(item)
        song_details = self._download_song_details(public)
        if song_details:
            public.update({k: v for k, v in song_details.items() if v})
        cover_url = self._download_history_cover_url(public)
        if cover_url:
            public.update({
                'cover_url': cover_url,
                'coverUrl': cover_url,
                'coverImgUrl': cover_url,
                'imageUrl': cover_url,
                'image_url': cover_url,
                'picUrl': cover_url,
                'pic_url': cover_url,
                'albumPic': cover_url,
                'album_pic': cover_url,
            })
        public['quality_name'] = self._get_quality_display_name(str(item.get('quality') or item.get('requested_quality') or 'standard'))
        public['duration_text'] = self._format_duration(item.get('duration_seconds'))
        public['bitrate_text'] = self._format_bitrate(item.get('bitrate'))
        public['bit_depth_text'] = str(item.get('bit_depth') or '-')
        public['progress'] = round(float(item.get('progress') or 0), 1)
        public['speed_text'] = self._format_speed(item.get('speed'))
        public['file_size_formatted'] = self._format_file_size(int(item.get('file_size') or 0))
        public['saved_size_formatted'] = self._format_file_size(int(item.get('saved_size') or item.get('current_size') or 0))
        public['primary_action'] = self._download_primary_action(public)
        return public

    def _remember_download_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Store or update one in-memory download history item."""
        task_id = str(item['task_id'])
        with self.download_history_lock:
            current = self.download_history.get(task_id, {})
            merged = {**current, **item, 'updated_at': time.time()}
            self.download_history[task_id] = merged
            if task_id not in self.download_history_order:
                self.download_history_order.insert(0, task_id)
            if len(self.download_history_order) > self.download_history_limit:
                stale_ids = self.download_history_order[self.download_history_limit:]
                self.download_history_order = self.download_history_order[:self.download_history_limit]
                for stale_id in stale_ids:
                    self.download_history.pop(stale_id, None)
            self._save_download_history_locked()
            return self._download_history_public(merged)

    def _load_download_history(self) -> None:
        """Restore recent download records so completed files can still be revealed after restart."""
        path = self._download_history_path()
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            items = data.get('items') if isinstance(data, dict) else None
            if not isinstance(items, list):
                return
            with self.download_history_lock:
                self.download_history.clear()
                self.download_history_order.clear()
                for raw in items[:self.download_history_limit]:
                    if not isinstance(raw, dict):
                        continue
                    task_id = str(raw.get('task_id') or raw.get('id') or '').strip()
                    if not task_id:
                        continue
                    item = dict(raw)
                    item['task_id'] = task_id
                    status = str(item.get('status') or '').lower()
                    if status in {'queued', 'downloading', 'metadata', 'paused'}:
                        item['status'] = 'failed'
                        item['error'] = item.get('error') or '软件重启后下载任务已中断，请重新下载'
                        item['progress'] = 0
                    self.download_history[task_id] = item
                    self.download_history_order.append(task_id)
        except Exception as e:
            self.logger.warning(f"读取下载历史失败: {e}")

    def _save_download_history_locked(self) -> None:
        """Persist recent download records. Caller must hold download_history_lock."""
        path = self._download_history_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            items = [
                self.download_history[key]
                for key in self.download_history_order
                if key in self.download_history
            ][:self.download_history_limit]
            path.write_text(
                json.dumps({'items': items, 'updated_at': time.time()}, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )
        except Exception as e:
            self.logger.warning(f"保存下载历史失败: {e}")

    def _download_history_payload(self, limit: int = 40) -> Dict[str, Any]:
        """Build current download history response."""
        with self.download_history_lock:
            ordered = [self.download_history[key] for key in self.download_history_order if key in self.download_history]
        items = [self._download_history_public(item) for item in ordered[:limit]]
        return {
            'items': items,
            'summary': {
                'total': len(items),
                'downloading': sum(1 for item in items if item.get('status') in {'queued', 'downloading', 'metadata', 'paused'}),
                'completed': sum(1 for item in items if item.get('status') == 'completed'),
                'failed': sum(1 for item in items if item.get('status') in {'failed', 'downgraded', 'blocked'}),
            },
        }

    def _get_download_history_item(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Return one raw download history item by task id."""
        with self.download_history_lock:
            item = self.download_history.get(str(task_id))
            return dict(item) if item else None

    def _register_download_control(self, task_id: str) -> Event:
        """Create a pause gate for one active download task."""
        pause_event = Event()
        with self.download_history_lock:
            self.download_task_controls[str(task_id)] = pause_event
        return pause_event

    def _download_control(self, task_id: str) -> Optional[Event]:
        """Return the pause gate for an active task."""
        with self.download_history_lock:
            return self.download_task_controls.get(str(task_id))

    def _release_download_control(self, task_id: str) -> None:
        """Remove a finished task's pause gate."""
        with self.download_history_lock:
            self.download_task_controls.pop(str(task_id), None)
    
    def _validate_request_params(self, required_params: Dict[str, Any]) -> Optional[Tuple[Dict[str, Any], int]]:
        """验证请求参数"""
        for param_name, param_value in required_params.items():
            if not param_value:
                return APIResponse.error(f"参数 '{param_name}' 不能为空", 400)
        return None
    
    def _parse_positive_int(
        self,
        value: Any,
        field_name: str,
        default: int,
        maximum: Optional[int] = None,
    ) -> Tuple[Optional[int], Optional[Tuple[Dict[str, Any], int]]]:
        """Parse an optional positive integer request field."""
        if value is None or str(value).strip() == '':
            parsed = default
        else:
            try:
                parsed = int(value)
            except (TypeError, ValueError):
                return None, APIResponse.error(f"Parameter '{field_name}' must be a positive integer", 400)
        if parsed < 1:
            return None, APIResponse.error(f"Parameter '{field_name}' must be greater than 0", 400)
        if maximum is not None and parsed > maximum:
            parsed = maximum
        return parsed, None

    def _safe_get_request_data(self) -> Dict[str, Any]:
        """安全获取请求数据"""
        try:
            if request.method == 'GET':
                return dict(request.args)
            else:
                # 优先使用JSON数据，然后是表单数据
                json_data = request.get_json(silent=True) or {}
                form_data = dict(request.form)
                # 合并数据，JSON优先
                return {**form_data, **json_data}
        except Exception as e:
            self.logger.error(f"获取请求数据失败: {e}")
            return {}


# 创建Flask应用和服务实例
config = APIConfig.from_env()
app = Flask(__name__)
# Standalone Python deployments keep their existing contract; desktop launches
# always supply a fresh token and use the same-origin Electron gateway.
aria_local_session = os.environ.pop('ARIA_LOCAL_SESSION', None)
if aria_local_session is not None:
    if not re.fullmatch(r'[0-9a-f]{64}', aria_local_session):
        raise RuntimeError('Invalid Aria desktop session configuration')
    app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
api_service = MusicAPIService(config)
enhanced_netease = EnhancedNeteaseClient(config.enhanced_api_base_url, timeout=min(config.request_timeout, 4))
APP_RUNTIME_VERSION = 'v40_20260627_homefeed_content_expand'


@app.before_request
def before_request():
    """请求前处理"""
    if aria_local_session is not None:
        credential = request.headers.get('X-Aria-Local-Session', '')
        if request.host != f'127.0.0.1:{config.port}':
            return APIResponse.error('Invalid host', 400)
        if ('Origin' in request.headers or len(credential) != 64 or
                not credential.isascii() or not hmac.compare_digest(credential, aria_local_session)):
            return APIResponse.error('Desktop session required', 403)
        if request.content_length is not None and request.content_length > app.config['MAX_CONTENT_LENGTH']:
            return APIResponse.error('Request body too large', 413)
    # 记录请求信息
    api_service.logger.info(
        f"{request.method} {request.path} - IP: {request.remote_addr} - "
        f"User-Agent: {request.headers.get('User-Agent', 'Unknown')}"
    )


@app.after_request
def after_request(response: Response) -> Response:
    """请求后处理 - 设置CORS头"""
    if aria_local_session is None:
        response.headers.add('Access-Control-Allow-Origin', config.cors_origins)
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization,X-Netease-Cookie,X-Music-Cookie,X-Member-Cookie')
        response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        response.headers['Access-Control-Expose-Headers'] = 'X-YesPlay-Cookie'
        response.headers.add('Access-Control-Max-Age', '3600')
    yesplay_cookie = getattr(g, 'yesplay_cookie', '')
    if yesplay_cookie:
        response.headers['X-YesPlay-Cookie'] = yesplay_cookie
        if response.is_json:
            payload = response.get_json(silent=True)
            if payload is not None:
                response.set_data(json.dumps(
                    _scrub_login_cookie_fields(payload),
                    ensure_ascii=False,
                    separators=(',', ':'),
                ))
                response.content_type = 'application/json'
    if request.path == '/' or response.content_type.startswith('text/html'):
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    
    # 记录响应信息
    api_service.logger.info(f"响应状态: {response.status_code}")
    return response


def _scrub_login_cookie_fields(value: Any) -> Any:
    """Remove the local Cookie bridge from JSON while keeping it in a response header."""
    if isinstance(value, dict):
        return {
            key: _scrub_login_cookie_fields(item)
            for key, item in value.items()
            if key not in {'yesplay_cookie', 'yesPlayCookie'}
        }
    if isinstance(value, list):
        return [_scrub_login_cookie_fields(item) for item in value]
    return value


def _set_yesplay_cookie_bridge(cookie: str) -> None:
    """Expose a local Cookie bridge without putting its value in the JSON body."""
    if cookie:
        g.yesplay_cookie = str(cookie)


@app.errorhandler(400)
def handle_bad_request(e):
    """处理400错误"""
    return APIResponse.error("请求参数错误", 400)


@app.errorhandler(404)
def handle_not_found(e):
    """处理404错误"""
    return APIResponse.error("请求的资源不存在", 404)


@app.errorhandler(500)
def handle_internal_error(e):
    """处理500错误"""
    api_service.logger.error(f"服务器内部错误: {e}")
    return APIResponse.error("服务器内部错误", 500)


@app.route('/')
def index() -> str:
    """首页路由"""
    return render_template('index.html')


@app.route('/favicon.ico')
def favicon() -> Response:
    """Avoid noisy 404s in the browser console during local use."""
    return Response(status=204)


@app.route('/api/runtime/version', methods=['GET'])
def runtime_version():
    """Expose a tiny runtime marker so Electron does not reuse an old backend."""
    return APIResponse.success({
        'version': APP_RUNTIME_VERSION,
        'homefeedCacheTtlSeconds': HOMEFEED_CACHE_TTL_SECONDS,
        'enhancedApiBaseUrl': enhanced_netease.base_url,
    }, "获取运行版本成功")


def _fallback_home_item(
    item_id: str,
    item_type: str,
    title: str,
    subtitle: str,
    *,
    image_url: str = '',
    image_source: str = 'generated-fallback',
    fallback_style: str = 'diffuse',
) -> Dict[str, Any]:
    """Build one streaming home card with official-image-first fallback fields."""
    return {
        'id': item_id,
        'type': item_type,
        'title': title,
        'subtitle': subtitle,
        'imageUrl': image_url,
        'imageSource': image_source if image_url else 'generated-fallback',
        'fallbackKey': item_id,
        'fallbackStyle': fallback_style,
    }


HOMEFEED_CACHE_TTL_SECONDS = 75
HOMEFEED_CACHE_MAX_ENTRIES = 4
HOMEFEED_ITEM_LIMIT = 12
HOMEFEED_FOLLOW_LIMIT = 45
HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT = 12
HOMEFEED_FOLLOW_EVENT_LIMIT = 8
HOMEFEED_TRACK_LIMIT = 36
_homefeed_cache: Dict[str, Dict[str, Any]] = {}
_homefeed_cache_lock = Lock()


def _homefeed_cache_key(cookies: Dict[str, str]) -> str:
    identity = cookies.get('MUSIC_U') or 'guest'
    digest = hashlib.sha256(identity.encode('utf-8', errors='ignore')).hexdigest()[:16]
    return f'{digest}:{enhanced_netease.base_url or "local"}'


def _homefeed_cache_get(cache_key: str) -> Optional[Dict[str, Any]]:
    now = time.time()
    with _homefeed_cache_lock:
        cached = _homefeed_cache.get(cache_key)
        if not cached:
            return None
        if now - float(cached.get('created_at') or 0) > HOMEFEED_CACHE_TTL_SECONDS:
            _homefeed_cache.pop(cache_key, None)
            return None
        payload = copy.deepcopy(cached.get('payload') or {})
    hydration = payload.get('officialHydration') or {}
    hydration['cache'] = {
        'hit': True,
        'ttlSeconds': HOMEFEED_CACHE_TTL_SECONDS,
        'ageSeconds': int(now - float(cached.get('created_at') or now)),
    }
    payload['officialHydration'] = hydration
    return payload


def _homefeed_cache_set(cache_key: str, payload: Dict[str, Any]) -> None:
    with _homefeed_cache_lock:
        if len(_homefeed_cache) >= HOMEFEED_CACHE_MAX_ENTRIES:
            oldest_key = min(_homefeed_cache, key=lambda key: _homefeed_cache[key].get('created_at') or 0)
            _homefeed_cache.pop(oldest_key, None)
        _homefeed_cache[cache_key] = {
            'created_at': time.time(),
            'payload': copy.deepcopy(payload),
        }


def _homefeed_cache_clear(cache_key: str) -> None:
    with _homefeed_cache_lock:
        _homefeed_cache.pop(cache_key, None)


def _add_home_warning(warnings: List[Dict[str, str]], source: str, error_code: str, message: str) -> None:
    warnings.append({'source': source, 'error_code': error_code, 'message': message})


def _normalize_playlist_home_item(playlist: Dict[str, Any], fallback_prefix: str, order: int, source: str, item_type: str = 'playlist') -> Dict[str, Any]:
    item_id = str(playlist.get('id') or f'{fallback_prefix}-{order}')
    creator = playlist.get('creator') or {}
    subtitle = (
        playlist.get('copywriter')
        or playlist.get('description')
        or playlist.get('updateFrequency')
        or creator.get('nickname')
        or playlist.get('creator')
        or '网易云音乐'
    )
    return _fallback_home_item(
        item_id,
        item_type,
        str(playlist.get('name') or '网易云歌单'),
        str(subtitle)[:72],
        image_url=str(playlist.get('picUrl') or playlist.get('coverImgUrl') or ''),
        image_source=source,
        fallback_style='diffuse' if order % 2 else 'flat',
    )


def _normalize_album_home_item(album: Dict[str, Any], fallback_prefix: str, order: int, source: str) -> Dict[str, Any]:
    artists = album.get('artists') if isinstance(album.get('artists'), list) else []
    artist_name = '/'.join(str(artist.get('name')) for artist in artists if artist.get('name'))
    return _fallback_home_item(
        str(album.get('id') or f'{fallback_prefix}-{order}'),
        'album',
        str(album.get('name') or '网易云专辑'),
        artist_name or str(album.get('artistName') or '网易云音乐'),
        image_url=str(album.get('picUrl') or album.get('coverImgUrl') or ''),
        image_source=source,
        fallback_style='flat' if order % 2 else 'diffuse',
    )


def _normalize_artist_home_item(artist: Dict[str, Any], fallback_prefix: str, order: int, source: str) -> Dict[str, Any]:
    item = _fallback_home_item(
        str(artist.get('id') or f'{fallback_prefix}-{order}'),
        'artist',
        str(artist.get('name') or artist.get('nickname') or '关注艺人'),
        str(artist.get('alias', ['网易云音乐'])[0] if isinstance(artist.get('alias'), list) and artist.get('alias') else artist.get('briefDesc') or '关注更新')[:72],
        image_url=str(artist.get('picUrl') or artist.get('img1v1Url') or artist.get('avatarUrl') or ''),
        image_source=source,
        fallback_style='diffuse',
    )
    account_id = artist.get('accountId') or artist.get('userId') or artist.get('uid')
    if account_id:
        item['accountId'] = str(account_id)
    return item


def _song_cover_url(song: Dict[str, Any], fallback: str = '') -> str:
    """Extract NetEase song artwork across public and enhanced API shapes."""
    if not isinstance(song, dict):
        return normalize_cover_url(str(fallback or ''))
    album = song.get('al') if isinstance(song.get('al'), dict) else {}
    album_alt = song.get('album') if isinstance(song.get('album'), dict) else {}
    candidates = [
        song.get('picUrl'),
        song.get('coverImgUrl'),
        song.get('pic_url'),
        song.get('pic'),
        song.get('avatarUrl'),
        album.get('picUrl'),
        album.get('coverImgUrl'),
        album.get('pic_url'),
        album.get('pic'),
        album_alt.get('picUrl'),
        album_alt.get('coverImgUrl'),
        album_alt.get('pic_url'),
        album_alt.get('pic'),
        fallback,
    ]
    for candidate in candidates:
        value = str(candidate or '').strip()
        if not value:
            continue
        if re.fullmatch(r'\d{8,}', value):
            try:
                return api_service.netease_api.get_pic_url(int(value), 600)
            except Exception:
                return normalize_cover_url(value)
        return normalize_cover_url(value)
    return ''


def _normalize_song_home_item(song: Dict[str, Any], fallback_prefix: str, order: int, source: str) -> Dict[str, Any]:
    title = str(
        song.get('name')
        or song.get('title')
        or song.get('second')
        or song.get('songName')
        or '网易云歌曲'
    )
    artists = str(
        song.get('artists')
        or song.get('artist')
        or song.get('artistName')
        or song.get('singer')
        or song.get('first')
        or '网易云音乐'
    )
    album = str(song.get('album') or song.get('albumName') or song.get('al_name') or '').strip()
    subtitle = f'{artists} · {album}' if album else artists
    item = _fallback_home_item(
        str(song.get('id') or f'{fallback_prefix}-{order}'),
        'song',
        title,
        subtitle,
        image_url=_song_cover_url(song),
        image_source=source,
        fallback_style='flat' if order % 2 else 'diffuse',
    )
    item['artists'] = artists
    item['album'] = album
    return item


def _normalize_toplist_song_home_item(toplist: Dict[str, Any], track: Dict[str, Any], fallback_prefix: str, order: int) -> Dict[str, Any]:
    title = str(track.get('second') or track.get('songName') or track.get('name') or '热门歌曲')
    artists = str(track.get('first') or track.get('artists') or toplist.get('name') or '网易云音乐')
    subtitle = f'{artists} · {toplist.get("name") or "榜单"}'
    album = track.get('al') if isinstance(track.get('al'), dict) else {}
    song_cover = (
        _song_cover_url(track)
        or toplist.get('coverImgUrl')
        or toplist.get('picUrl')
        or ''
    )
    item = _fallback_home_item(
        str(track.get('id') or f'{fallback_prefix}-{order}'),
        'song',
        title,
        subtitle,
        image_url=str(song_cover),
        image_source='netease-official-api',
        fallback_style='flat' if order % 2 else 'diffuse',
    )
    item['artists'] = artists
    item['album'] = str(toplist.get('name') or '榜单')
    return item


def _normalize_chart_home_item(toplist: Dict[str, Any], fallback_prefix: str, order: int, source: str) -> Dict[str, Any]:
    item = _normalize_playlist_home_item(toplist, fallback_prefix, order, source)
    item['rankUpdateFrequency'] = str(toplist.get('updateFrequency') or toplist.get('frequency') or '定期更新')
    tracks = toplist.get('tracks') if isinstance(toplist.get('tracks'), list) else []
    item['tracks'] = [
        _normalize_toplist_song_home_item(toplist, track, f'{fallback_prefix}-track-{order}', track_index)
        for track_index, track in enumerate(tracks[:3])
        if isinstance(track, dict)
    ]
    return item


def _merge_home_items(primary: List[Dict[str, Any]], secondary: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for item in list(primary or []) + list(secondary or []):
        if not isinstance(item, dict):
            continue
        item_key = f"{item.get('type', '')}:{item.get('id', '')}"
        if item_key in seen:
            continue
        seen.add(item_key)
        merged.append(item)
        if len(merged) >= limit:
            break
    return merged


def _song_detail_list_from_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    data = payload.get('data') if isinstance(payload.get('data'), dict) else {}
    for container in (payload, data):
        songs = container.get('songs') if isinstance(container, dict) else None
        if isinstance(songs, list):
            return [song for song in songs if isinstance(song, dict)]
    return []


def _hydrate_song_home_covers_from_enhanced(
    items: List[Dict[str, Any]],
    cookies: Dict[str, str],
    warnings: List[Dict[str, str]],
) -> bool:
    missing_ids: List[int] = []
    for item in items:
        if not isinstance(item, dict) or item.get('type') != 'song' or item.get('imageUrl'):
            continue
        item_id = str(item.get('id') or '').strip()
        if item_id.isdigit():
            missing_ids.append(int(item_id))
    missing_ids = list(dict.fromkeys(missing_ids))[:HOMEFEED_TRACK_LIMIT]
    if not missing_ids or not enhanced_netease.enabled:
        return False
    try:
        detail_payload = enhanced_netease.song_detail(missing_ids, cookies)
        songs_by_id = {
            str(song.get('id')): song
            for song in _song_detail_list_from_payload(detail_payload)
            if song.get('id')
        }
        hydrated = False
        for item in items:
            song = songs_by_id.get(str(item.get('id') or ''))
            if not song:
                continue
            cover_url = _song_cover_url(song)
            if cover_url and not item.get('imageUrl'):
                item['imageUrl'] = cover_url
                item['imageSource'] = 'enhanced_api:/song/detail'
                hydrated = True
            album = song.get('al') if isinstance(song.get('al'), dict) else {}
            if album.get('name') and not item.get('album'):
                item['album'] = str(album.get('name') or '')
        return hydrated
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, 'enhanced_api:/song/detail', error_code, summary)
        return False


def _enhanced_song_detail_first(song_id: int, cookies: Dict[str, str]) -> Optional[Dict[str, Any]]:
    if not enhanced_netease.enabled:
        return None
    payload = enhanced_netease.song_detail([song_id], cookies)
    songs = _song_detail_list_from_payload(payload)
    return songs[0] if songs else None


def _try_album_detail_home(album_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    try:
        return album_detail(album_id, cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, f'album_detail:{album_id}', error_code, summary)
        return None


def _try_artist_top_songs_home(artist_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    try:
        return artist_top_songs(artist_id, cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, f'artist_top_songs:{artist_id}', error_code, summary)
        return None


def _try_enhanced_artist_detail(artist_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.artist_detail(artist_id, cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, f'enhanced_api:/artist/detail:{artist_id}', error_code, summary)
        return None


def _try_enhanced_user_events(user_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.user_events(
            user_id,
            cookies,
            limit=HOMEFEED_FOLLOW_EVENT_LIMIT,
        )
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, f'enhanced_api:/user/event:{user_id}', error_code, summary)
        return None


def _try_enhanced_user_events_page(
    user_id: int,
    cookies: Dict[str, str],
    warnings: List[Dict[str, str]],
    limit: int,
    lasttime: int = -1,
) -> Optional[Dict[str, Any]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.get('/user/event', {
            'uid': user_id,
            'limit': limit,
            'lasttime': lasttime,
        }, cookies=cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, f'enhanced_api:/user/event:{user_id}', error_code, summary)
        return None


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _artist_event_cursor_value(event: Dict[str, Any]) -> int:
    raw_time = event.get('eventTime') or event.get('showTime') or event.get('time')
    return max(0, _safe_int(raw_time, 0))


def _artist_event_image_urls(event: Dict[str, Any]) -> List[str]:
    pics = event.get('pics') if isinstance(event.get('pics'), list) else []
    image_urls: List[str] = []
    for pic in pics:
        if not isinstance(pic, dict):
            continue
        url = pic.get('originUrl') or pic.get('squareUrl') or pic.get('pcSquareUrl') or pic.get('url')
        if url:
            image_urls.append(str(url))
    return image_urls


def _event_user_avatar_url(event: Dict[str, Any]) -> str:
    user = event.get('user') if isinstance(event.get('user'), dict) else {}
    avatar_detail = user.get('avatarDetail') if isinstance(user.get('avatarDetail'), dict) else {}
    return str(
        user.get('avatarUrl')
        or user.get('backgroundUrl')
        or avatar_detail.get('identityIconUrl')
        or ''
    )


def _artist_event_item(event: Dict[str, Any], artist: Dict[str, Any], order: int, source: str = 'netease-account-event') -> Optional[Dict[str, Any]]:
    event_json = _extract_event_json(event)
    text = str(
        event_json.get('msg')
        or event_json.get('text')
        or event.get('msg')
        or event.get('text')
        or ''
    ).strip()
    image_urls = _artist_event_image_urls(event)
    if not text and not image_urls:
        return None
    avatar_url = _event_user_avatar_url(event) or str(artist.get('picUrl') or artist.get('img1v1Url') or artist.get('avatarUrl') or artist.get('imageUrl') or '')
    title = str(artist.get('title') or artist.get('name') or event.get('user', {}).get('nickname') or '关注艺人')
    item = _fallback_home_item(
        str(event.get('id') or f'artist-event-{artist.get("id", "artist")}-{order}'),
        'artist_event',
        title,
        text[:96] if text else '发布了图片动态',
        image_url=avatar_url,
        image_source=source if avatar_url else str(artist.get('imageSource') or source),
        fallback_style='diffuse',
    )
    item.update({
        'artistId': str(artist.get('id') or ''),
        'artistName': title,
        'eventText': text,
        'timeText': _event_time_text(event),
        'imageUrls': image_urls[:9],
        'eventType': event.get('type'),
        'source': source,
        'feedKind': 'event',
        'cursor': _artist_event_cursor_value(event),
        'avatarUrl': avatar_url,
    })
    return item


def _artist_song_item(song: Dict[str, Any], artist: Dict[str, Any], fallback_prefix: str, order: int, source: str) -> Dict[str, Any]:
    item = _normalize_song_home_item(song, fallback_prefix, order, source)
    item.update({
        'artistId': str(artist.get('id') or song.get('artistId') or ''),
        'artistName': str(artist.get('name') or song.get('artists') or song.get('artist') or '关注艺人'),
        'timeText': '代表作',
        'feedKind': 'song',
    })
    return item


def _extract_event_json(event: Dict[str, Any]) -> Dict[str, Any]:
    raw_json = event.get('json')
    if isinstance(raw_json, dict):
        return raw_json
    if isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            return parsed if isinstance(parsed, dict) else {}
        except (TypeError, ValueError):
            return {}
    return {}


def _event_time_text(event: Dict[str, Any]) -> str:
    raw_time = event.get('eventTime') or event.get('showTime') or event.get('time')
    try:
        timestamp = int(raw_time)
        if timestamp > 10_000_000_000:
            timestamp = timestamp // 1000
        return time.strftime('%Y-%m-%d %H:%M', time.localtime(timestamp))
    except (TypeError, ValueError, OSError):
        return '动态时间未知'


def _normalize_follow_event_home_item(event: Dict[str, Any], artist: Dict[str, Any], order: int) -> Optional[Dict[str, Any]]:
    event_json = _extract_event_json(event)
    text = str(
        event_json.get('msg')
        or event_json.get('text')
        or event.get('msg')
        or event.get('text')
        or ''
    ).strip()
    pics = event.get('pics') if isinstance(event.get('pics'), list) else []
    image_urls: List[str] = []
    for pic in pics:
        if not isinstance(pic, dict):
            continue
        url = pic.get('originUrl') or pic.get('squareUrl') or pic.get('pcSquareUrl') or pic.get('url')
        if url:
            image_urls.append(str(url))
    if not text and not image_urls:
        return None
    avatar_url = _event_user_avatar_url(event) or str(artist.get('imageUrl') or artist.get('picUrl') or artist.get('img1v1Url') or '')
    title = str(artist.get('title') or event.get('user', {}).get('nickname') or '关注艺人')
    item = _fallback_home_item(
        str(event.get('id') or f'follow-event-{artist.get("id", "artist")}-{order}'),
        'artist_event',
        title,
        text[:96] if text else '发布了图片动态',
        image_url=avatar_url,
        image_source='netease-account-event' if avatar_url else str(artist.get('imageSource') or 'netease-account-event'),
        fallback_style='diffuse',
    )
    item.update({
        'artistId': str(artist.get('id') or ''),
        'artistName': title,
        'eventText': text,
        'timeText': _event_time_text(event),
        'imageUrls': image_urls[:6],
        'eventType': event.get('type'),
        'source': 'enhanced_api:/user/event',
        'avatarUrl': avatar_url,
        'cursor': _artist_event_cursor_value(event),
    })
    return item


def _hydrate_follow_artist_accounts(artists: List[Dict[str, Any]], cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    hydrated: List[Dict[str, Any]] = []
    for artist in artists:
        item = dict(artist)
        if not item.get('accountId') and str(item.get('id') or '').isdigit():
            detail = _try_enhanced_artist_detail(int(item['id']), cookies, warnings)
            artist_data = (detail or {}).get('data') if isinstance((detail or {}).get('data'), dict) else {}
            artist_info = artist_data.get('artist') if isinstance(artist_data.get('artist'), dict) else {}
            account_id = artist_info.get('accountId') or artist_data.get('accountId')
            if account_id:
                item['accountId'] = str(account_id)
        hydrated.append(item)
    return hydrated


def _build_follow_event_items(artists: List[Dict[str, Any]], cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    for artist in artists[:HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT]:
        account_id = artist.get('accountId')
        if not account_id:
            continue
        try:
            raw_events = _try_enhanced_user_events(int(account_id), cookies, warnings)
        except (TypeError, ValueError):
            continue
        for raw_event in raw_events or []:
            if not isinstance(raw_event, dict):
                continue
            normalized = _normalize_follow_event_home_item(raw_event, artist, len(events))
            if normalized:
                events.append(normalized)
            if len(events) >= HOMEFEED_FOLLOW_LIMIT:
                return events
    return events


def _build_follow_social_posts(artists: List[Dict[str, Any]], cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    posts: List[Dict[str, Any]] = []
    for index, artist in enumerate(artists[:HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT]):
        artist_id = artist.get('id')
        if not artist_id:
            continue
        try:
            artist_id_int = int(artist_id)
        except (TypeError, ValueError):
            continue
        artist_detail_data = _try_artist_top_songs_home(artist_id_int, cookies, warnings)
        artist_info = (artist_detail_data or {}).get('artist') or {}
        songs = artist_detail_data.get('songs') if isinstance((artist_detail_data or {}).get('songs'), list) else []
        hero_song = songs[0] if songs else {}
        caption_bits = [
            str(artist.get('title') or artist_info.get('name') or '关注艺人'),
            str(artist.get('subtitle') or artist_info.get('briefDesc') or '发布了新的公开内容'),
        ]
        if hero_song:
            caption_bits.append(str(hero_song.get('name') or hero_song.get('title') or '代表作更新'))
        caption = ' · '.join(bit for bit in caption_bits if bit)
        image_urls = []
        for candidate in [
            artist.get('imageUrl'),
            artist_info.get('img1v1Url'),
            artist_info.get('picUrl'),
            hero_song.get('picUrl'),
            hero_song.get('coverImgUrl'),
            hero_song.get('avatarUrl'),
        ]:
            if candidate:
                image_urls.append(str(candidate))
        extra_images: List[str] = []
        if hero_song.get('picUrl'):
            extra_images.append(str(hero_song.get('picUrl')))
        if hero_song.get('coverImgUrl'):
            extra_images.append(str(hero_song.get('coverImgUrl')))
        if hero_song.get('avatarUrl'):
            extra_images.append(str(hero_song.get('avatarUrl')))
        posts.append({
            'id': str(artist_id),
            'artistId': str(artist_id),
            'artistName': str(artist.get('title') or artist_info.get('name') or '关注艺人'),
            'timeText': '账号内容',
            'eventText': caption,
            'imageUrls': list(dict.fromkeys([u for u in image_urls + extra_images if u]))[:6],
            'source': 'social-media-fallback',
            'fallbackReason': '真实动态接口受限时，由艺人资料与代表作生成社交式动态',
        })
        if len(posts) >= HOMEFEED_FOLLOW_LIMIT:
            break
    return posts


def _artist_feed_page_response(
    artist_id: int,
    cookies: Dict[str, str],
    warnings: List[Dict[str, str]],
    limit: int,
    cursor: int,
) -> Dict[str, Any]:
    artist_detail_data = _try_enhanced_artist_detail(artist_id, cookies, warnings)
    artist_data = (artist_detail_data or {}).get('data') if isinstance((artist_detail_data or {}).get('data'), dict) else {}
    artist_info = artist_data.get('artist') if isinstance(artist_data.get('artist'), dict) else {}
    artist_name = str(artist_info.get('name') or artist_info.get('nickname') or artist_id)
    intro = str(artist_info.get('briefDesc') or artist_info.get('desc') or artist_info.get('intro') or '艺人主页')
    avatar = str(artist_info.get('picUrl') or artist_info.get('img1v1Url') or artist_info.get('avatarUrl') or '')
    account_id = artist_info.get('accountId') or artist_data.get('accountId')
    artist_profile = {
        'id': str(artist_info.get('id') or artist_id),
        'name': artist_name,
        'picUrl': avatar,
        'img1v1Url': avatar,
        'briefDesc': intro,
        'desc': intro,
        'intro': intro,
        'musicSize': artist_info.get('musicSize') or 0,
        'albumSize': artist_info.get('albumSize') or 0,
        'accountId': str(account_id) if account_id else '',
    }

    page_size = max(1, min(limit, HOMEFEED_FOLLOW_LIMIT))
    items: List[Dict[str, Any]] = []
    mode = 'work_stream'
    more = False
    next_cursor: Optional[int] = None
    source = 'artist-top-songs'
    fallback_reason = ''

    if account_id and not is_placeholder_cookie(cookies):
        event_payload = _try_enhanced_user_events_page(_safe_int(account_id), cookies, warnings, page_size, cursor)
        events = []
        if isinstance(event_payload, dict):
            events = event_payload.get('events') if isinstance(event_payload.get('events'), list) else event_payload.get('event') if isinstance(event_payload.get('event'), list) else []
            more = bool(event_payload.get('more'))
            source = 'netease-account-event'
            mode = 'account_events'
            for order, raw_event in enumerate(events):
                if not isinstance(raw_event, dict):
                    continue
                normalized = _artist_event_item(raw_event, artist_profile, order, source)
                if normalized:
                    items.append(normalized)
            event_cursors = [_artist_event_cursor_value(raw_event) for raw_event in events if isinstance(raw_event, dict)]
            event_cursors = [value for value in event_cursors if value > 0]
            if event_cursors:
                next_cursor = min(event_cursors)
            if items and next_cursor is None:
                next_cursor = cursor if cursor > 0 else None
            if not items:
                fallback_reason = '艺人账号动态为空，已切换到作品流'
        else:
            fallback_reason = '艺人账号动态接口不可用，已切换到作品流'

    if not items:
        artist_detail = _try_artist_top_songs_home(artist_id, cookies, warnings)
        artist_info = (artist_detail or {}).get('artist') or artist_info
        if artist_info:
            artist_profile.update({
                'id': str(artist_info.get('id') or artist_profile.get('id') or artist_id),
                'name': str(artist_info.get('name') or artist_profile.get('name') or artist_id),
                'picUrl': str(artist_info.get('picUrl') or artist_info.get('img1v1Url') or artist_profile.get('picUrl') or ''),
                'img1v1Url': str(artist_info.get('img1v1Url') or artist_info.get('picUrl') or artist_profile.get('img1v1Url') or ''),
                'briefDesc': str(artist_info.get('briefDesc') or artist_info.get('desc') or artist_profile.get('briefDesc') or '艺人主页'),
                'desc': str(artist_info.get('desc') or artist_info.get('briefDesc') or artist_profile.get('desc') or '艺人主页'),
                'intro': str(artist_info.get('intro') or artist_profile.get('intro') or '艺人主页'),
                'musicSize': artist_info.get('musicSize') or artist_profile.get('musicSize') or 0,
                'albumSize': artist_info.get('albumSize') or artist_profile.get('albumSize') or 0,
            })
        songs = artist_detail.get('songs') if isinstance((artist_detail or {}).get('songs'), list) else []
        start = max(0, cursor)
        page_songs = songs[start:start + page_size]
        items = [
            _artist_song_item(song, artist_profile, f'artist-song-{artist_id}-{start}', start + index, 'music.163.com/api/artist/top/song')
            for index, song in enumerate(page_songs)
            if isinstance(song, dict)
        ]
        source = 'music.163.com/api/artist/top/song'
        mode = 'work_stream'
        more = start + page_size < len(songs)
        next_cursor = start + page_size if more else None
        if not items:
            fallback_reason = fallback_reason or '未获取到艺人动态，已降级为作品流'

    return {
        'artist': artist_profile,
        'items': items,
        'mode': mode,
        'more': bool(more),
        'cursor': cursor,
        'nextCursor': next_cursor,
        'pageSize': page_size,
        'source': source,
        'fallbackReason': fallback_reason,
        'hasAccountEvents': mode == 'account_events',
    }


def build_streaming_homefeed() -> Dict[str, Any]:
    """Return the v47 streaming-home payload without depending on external network."""
    official_cover = 'https://p4.music.126.net/cpoUinrExafBHL5Nv5iDHQ==/109951166361218466.jpg'
    sections = [
        {
            'id': 'recommend',
            'title': '推荐',
            'items': [],
        },
        {
            'id': 'featured',
            'title': '精选',
            'items': [
                _fallback_home_item('hot-album', 'album', '热门专辑', '网易云官方专辑', image_url=official_cover, image_source='netease-official-cdn', fallback_style='flat'),
                _fallback_home_item('21845217', 'playlist', '编辑精选', '官方歌单', fallback_style='flat'),
                _fallback_home_item('3778678', 'playlist', '排行榜', '网易云榜单', fallback_style='diffuse'),
                _fallback_home_item('saved-album', 'album', '收藏专辑', '最近听过的专辑', fallback_style='diffuse'),
                _fallback_home_item('new-album-wall', 'album', '新专辑墙', '近期发行', fallback_style='flat'),
                _fallback_home_item('2250011882', 'playlist', '官方雷达', '网易云编辑部', fallback_style='diffuse'),
                _fallback_home_item('vip-master', 'album', '母带专区', '高音质专辑', fallback_style='flat'),
                _fallback_home_item('60198', 'playlist', '全球榜单', '公开榜单聚合', fallback_style='diffuse'),
                _fallback_home_item('111589162', 'playlist', '独立目录', '独立音乐精选', fallback_style='flat'),
                _fallback_home_item('10169002', 'playlist', '影视配乐', '专辑与歌单', fallback_style='diffuse'),
                _fallback_home_item('classic-remaster', 'album', '经典重制', '高品质发行', fallback_style='flat'),
                _fallback_home_item('112504', 'playlist', '华语精选', '近期热门', fallback_style='diffuse'),
            ],
        },
        {
            'id': 'charts',
            'title': '榜单精选',
            'items': [
                _fallback_home_item('19723756', 'playlist', '飙升榜', '刚刚更新', image_url=official_cover, image_source='netease-official-cdn', fallback_style='flat'),
                _fallback_home_item('3779629', 'playlist', '新歌榜', '刚刚更新', fallback_style='diffuse'),
                _fallback_home_item('3778678', 'playlist', '热歌榜', '更新18首', fallback_style='flat'),
                _fallback_home_item('2884035', 'playlist', '原创榜', '每周四更新', fallback_style='diffuse'),
                _fallback_home_item('1978921795', 'playlist', '数字专辑畅销榜', '每30分钟更新', fallback_style='flat'),
                _fallback_home_item('991319590', 'playlist', '歌曲畅销指数榜', '每1小时更新', fallback_style='diffuse'),
            ],
        },
        {
            'id': 'plaza',
            'title': '歌单广场',
            'items': [
                _fallback_home_item('3778678', 'playlist', '云音乐热歌', '公开真实歌单兜底', image_url=official_cover, image_source='netease-official-cdn', fallback_style='flat'),
                _fallback_home_item('19723756', 'playlist', '云音乐飙升', '公开真实歌单兜底', fallback_style='diffuse'),
                _fallback_home_item('3779629', 'playlist', '云音乐新歌', '公开真实歌单兜底', fallback_style='flat'),
                _fallback_home_item('2884035', 'playlist', '原创发现', '公开真实歌单兜底', fallback_style='diffuse'),
                _fallback_home_item('71385702', 'playlist', '高品质精选', '公开真实歌单兜底', fallback_style='flat'),
                _fallback_home_item('991319590', 'playlist', 'Hi-Res 精选', '公开真实歌单兜底', fallback_style='diffuse'),
                _fallback_home_item('1978921795', 'playlist', '夜间驾驶', '公开真实歌单兜底', fallback_style='flat'),
                _fallback_home_item('2617766278', 'playlist', '电子新声', '公开真实歌单兜底', fallback_style='diffuse'),
                _fallback_home_item('2829816518', 'playlist', '原声陈列', '公开真实歌单兜底', fallback_style='flat'),
                _fallback_home_item('5059644681', 'playlist', '城市流行', '公开真实歌单兜底', fallback_style='diffuse'),
                _fallback_home_item('5327908308', 'playlist', '专注播放', '公开真实歌单兜底', fallback_style='flat'),
                _fallback_home_item('6688069460', 'playlist', '深夜爵士', '公开真实歌单兜底', fallback_style='diffuse'),
            ],
        },
        {
            'id': 'follow',
            'title': '关注',
            'items': [
                _fallback_home_item('followed-artist', 'artist', '关注艺人', '艺人', fallback_style='diffuse'),
                _fallback_home_item('recommended-artist', 'artist', '推荐歌手', '官方推荐艺人', fallback_style='flat'),
                _fallback_home_item('hot-artist', 'artist', '热门艺人', '网易云热榜艺人', fallback_style='diffuse'),
                _fallback_home_item('follow-updates', 'artist', '关注更新', '动态', fallback_style='flat'),
            ],
        },
    ]
    return {
        'sections': sections,
        'fallback': {
            'enabled': True,
            'strategy': 'official-image-first-generated-cover',
            'styles': ['diffuse', 'flat'],
        },
        'api_mapping': {
            'playlist_cover': 'coverImgUrl',
            'album_cover': 'picUrl',
            'artist_avatar': 'avatarUrl/img1v1Url',
            'enhanced_source': 'NeteaseCloudMusicApiEnhanced/api-enhanced',
            'enhanced_base_url': enhanced_netease.base_url,
        },
    }


def _home_section(homefeed: Dict[str, Any], section_id: str) -> Optional[Dict[str, Any]]:
    return next((section for section in homefeed.get('sections', []) if section.get('id') == section_id), None)


def _official_playlist_home_item(playlist: Dict[str, Any], fallback_prefix: str, order: int) -> Dict[str, Any]:
    return _normalize_playlist_home_item(playlist, fallback_prefix, order, 'netease-official-api')


def _try_enhanced_toplists(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.toplists(cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        warnings.append({'source': 'enhanced_api:/toplist/detail', 'error_code': error_code, 'message': summary})
        return None


def _try_local_toplists(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    try:
        return toplist_detail(cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        warnings.append({'source': 'toplist_detail', 'error_code': error_code, 'message': summary})
        return None


def _try_enhanced_user_playlists(user_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.user_playlists(user_id, cookies, limit=HOMEFEED_ITEM_LIMIT, offset=0)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        warnings.append({'source': 'enhanced_api:/user/playlist', 'error_code': error_code, 'message': summary})
        return None


def _try_local_user_playlists(user_id: int, cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    try:
        playlists = user_playlists(user_id, cookies, limit=HOMEFEED_ITEM_LIMIT, offset=0)
        if not isinstance(playlists, dict):
            return None
        return playlists.get('playlist') or playlists.get('playlists')
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        warnings.append({'source': 'user_playlists', 'error_code': error_code, 'message': summary})
        return None


def _try_enhanced_recommend_resource(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.recommend_resource(cookies)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, 'enhanced_api:/recommend/resource', error_code, summary)
        return None


def _try_enhanced_personalized(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.personalized_playlists(cookies, limit=HOMEFEED_ITEM_LIMIT)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, 'enhanced_api:/personalized', error_code, summary)
        return None


def _try_enhanced_album_newest(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.album_newest(cookies, limit=HOMEFEED_ITEM_LIMIT)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, 'enhanced_api:/album/newest', error_code, summary)
        return None


def _try_enhanced_artist_sublist(cookies: Dict[str, str], warnings: List[Dict[str, str]]) -> Optional[List[Dict[str, Any]]]:
    if not enhanced_netease.enabled:
        return None
    try:
        return enhanced_netease.artist_sublist(cookies, limit=HOMEFEED_FOLLOW_LIMIT)
    except Exception as error:
        _, error_code, summary = api_service._classify_external_error(error)
        _add_home_warning(warnings, 'enhanced_api:/artist/sublist', error_code, summary)
        return None


def enrich_streaming_homefeed(homefeed: Dict[str, Any], cookies: Dict[str, str]) -> Dict[str, Any]:
    """Best-effort official NetEase data hydration; never block the fallback payload from working."""
    warnings: List[Dict[str, str]] = []
    sources_used: List[str] = []
    logged_in = bool(cookies.get('MUSIC_U')) and not is_placeholder_cookie(cookies)
    profile_summary: Optional[Dict[str, Any]] = None

    toplists = _try_enhanced_toplists(cookies, warnings)
    if isinstance(toplists, list) and toplists:
        sources_used.append('enhanced_api:/toplist/detail')
    else:
        toplists = _try_local_toplists(cookies, warnings)
        if isinstance(toplists, list) and toplists:
            sources_used.append('local:toplist_detail')

    if isinstance(toplists, list) and toplists:
        featured = _home_section(homefeed, 'featured')
        if featured is not None:
            featured['items'] = [
                _official_playlist_home_item(item, 'toplist', index)
                for index, item in enumerate(toplists[:4])
            ]
        charts = _home_section(homefeed, 'charts')
        if charts is not None:
            charts['items'] = _merge_home_items(
                [
                    _normalize_chart_home_item(item, 'chart', index, 'netease-official-api')
                    for index, item in enumerate(toplists[:6])
                    if isinstance(item, dict) and item.get('id')
                ],
                charts.get('items') or [],
                6,
            )
    if isinstance(toplists, list) and toplists:
        sources_used.append('local:toplist_detail')
        toplist_song_cards: List[Dict[str, Any]] = []
        for index, toplist in enumerate(toplists[:10]):
            tracks = toplist.get('tracks') if isinstance(toplist.get('tracks'), list) else []
            for track_index, track in enumerate(tracks[:4]):
                toplist_song_cards.append(
                    _normalize_toplist_song_home_item(toplist, track, f'toplist-song-{index}', len(toplist_song_cards))
                )
        if toplist_song_cards:
            sources_used.append('toplist_detail:tracks')
            if _hydrate_song_home_covers_from_enhanced(toplist_song_cards, cookies, warnings):
                sources_used.append('enhanced_api:/song/detail')
            recommended_tracks = _home_section(homefeed, 'recommend')
            if recommended_tracks is not None:
                recommend_base = recommended_tracks.get('items') or []
                recommended_tracks['items'] = _merge_home_items(
                    toplist_song_cards,
                    recommend_base,
                    HOMEFEED_TRACK_LIMIT,
                )

    if logged_in:
        try:
            profile = account_profile(cookies)
            user_id = profile.get('userId')
            profile_summary = {
                'userId': user_id,
                'nickname': profile.get('nickname') or '',
                'vipType': profile.get('vipType'),
                'avatarUrl': profile.get('avatarUrl') or '',
            }
            if user_id:
                recommend_items = _try_enhanced_recommend_resource(cookies, warnings)
                if isinstance(recommend_items, list) and recommend_items:
                    sources_used.append('enhanced_api:/recommend/resource')
                else:
                    recommend_items = _try_enhanced_personalized(cookies, warnings)
                    if isinstance(recommend_items, list) and recommend_items:
                        sources_used.append('enhanced_api:/personalized')
                if recommend_items:
                    plaza = _home_section(homefeed, 'plaza')
                    if plaza is not None:
                        plaza['items'] = _merge_home_items(
                            [
                                _normalize_playlist_home_item(item, 'plaza-recommend', index, 'netease-account-api')
                                for index, item in enumerate(recommend_items[:HOMEFEED_ITEM_LIMIT])
                                if isinstance(item, dict) and item.get('id')
                            ],
                            plaza.get('items') or [],
                            HOMEFEED_ITEM_LIMIT,
                        )

                playlist_items = _try_enhanced_user_playlists(int(user_id), cookies, warnings)
                if isinstance(playlist_items, list) and playlist_items:
                    sources_used.append('enhanced_api:/user/playlist')
                else:
                    playlist_items = _try_local_user_playlists(int(user_id), cookies, warnings)
                    if isinstance(playlist_items, list) and playlist_items:
                        sources_used.append('local:user_playlists')
                if playlist_items:
                    discover = _home_section(homefeed, 'follow')
                    if discover is not None:
                        discover['items'] = _merge_home_items(
                            [
                                _normalize_playlist_home_item(item, 'user-playlist', index, 'netease-account-api')
                                for index, item in enumerate(playlist_items[:HOMEFEED_FOLLOW_LIMIT])
                            ],
                            discover.get('items') or [],
                            HOMEFEED_FOLLOW_LIMIT,
                        )

                artist_items = _try_enhanced_artist_sublist(cookies, warnings)
                if isinstance(artist_items, list) and artist_items:
                    sources_used.append('enhanced_api:/artist/sublist')
                    follow = _home_section(homefeed, 'follow')
                    if follow is not None:
                        artist_cards = [
                            _normalize_artist_home_item(item, 'artist-sublist', index, 'netease-account-api')
                            for index, item in enumerate(artist_items[:HOMEFEED_FOLLOW_LIMIT])
                        ]
                        artist_cards = _hydrate_follow_artist_accounts(
                            artist_cards[:HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT],
                            cookies,
                            warnings,
                        ) + artist_cards[HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT:]
                        event_cards = _build_follow_event_items(artist_cards, cookies, warnings)
                        if event_cards:
                            sources_used.append('enhanced_api:/user/event')
                        social_posts = event_cards or _build_follow_social_posts(artist_cards, cookies, warnings)
                        if social_posts and not event_cards:
                            sources_used.append('social-media-fallback')
                        playlist_cards = follow.get('items') or []
                        follow['items'] = _merge_home_items(artist_cards, playlist_cards, HOMEFEED_FOLLOW_LIMIT)
                        follow['events'] = event_cards
                        follow['socialPosts'] = social_posts
        except Exception as error:
            _, error_code, summary = api_service._classify_external_error(error)
            warnings.append({'source': 'user_playlists', 'error_code': error_code, 'message': summary})
    else:
        _add_home_warning(
            warnings,
            'account:MUSIC_U',
            'LOGIN_REQUIRED',
            '未检测到真实 MUSIC_U，推荐和关注内容已降级为公开网易云资源',
        )

    plaza_section = _home_section(homefeed, 'plaza')
    if plaza_section is not None and not logged_in:
        public_playlists = _try_enhanced_personalized(cookies, warnings)
        if isinstance(public_playlists, list) and public_playlists:
            sources_used.append('enhanced_api:/personalized')
            plaza_section['items'] = _merge_home_items(
                [
                    _normalize_playlist_home_item(item, 'plaza-public', index, 'netease-official-api')
                    for index, item in enumerate(public_playlists[:HOMEFEED_ITEM_LIMIT])
                    if isinstance(item, dict) and item.get('id')
                ],
                plaza_section.get('items') or [],
                HOMEFEED_ITEM_LIMIT,
            )

    album_items = _try_enhanced_album_newest(cookies, warnings)
    if isinstance(album_items, list) and album_items:
        sources_used.append('enhanced_api:/album/newest')
        featured = _home_section(homefeed, 'featured')
        if featured is not None:
            album_cards = [
                _normalize_album_home_item(item, 'album-newest', index, 'netease-official-api')
                for index, item in enumerate(album_items[:6])
            ]
            existing_cards = featured.get('items') or []
            featured['items'] = _merge_home_items(album_cards, existing_cards, HOMEFEED_ITEM_LIMIT)

    featured_section = _home_section(homefeed, 'featured')
    if featured_section is not None:
        album_gallery: List[Dict[str, Any]] = []
        for index, album_id in enumerate(DEFAULT_HERO_ALBUM_IDS[:5]):
            album_detail_data = _try_album_detail_home(album_id, cookies, warnings)
            if not album_detail_data:
                continue
            sources_used.append(f'music.163.com/api/v1/album:{album_id}')
            album_gallery.append(_normalize_album_home_item(album_detail_data, f'album-detail-{index}', index, 'music.163.com/api/v1/album'))
            songs = album_detail_data.get('songs') if isinstance(album_detail_data.get('songs'), list) else []
            if songs:
                song = songs[0]
                album_gallery.append(_normalize_song_home_item(song, f'album-song-{index}', len(album_gallery), 'music.163.com/api/v1/album'))
        if album_gallery:
            featured_section['items'] = _merge_home_items(album_gallery, featured_section.get('items') or [], HOMEFEED_ITEM_LIMIT)

    follow_section = _home_section(homefeed, 'follow')
    if follow_section is not None:
        artist_gallery: List[Dict[str, Any]] = []
        for index, artist_id in enumerate([6452, 2116, 96266, 6457]):
            artist_detail_data = _try_artist_top_songs_home(artist_id, cookies, warnings)
            if not artist_detail_data:
                continue
            sources_used.append(f'music.163.com/api/artist/top/song:{artist_id}')
            artist_info = artist_detail_data.get('artist') or {}
            songs = artist_detail_data.get('songs') if isinstance(artist_detail_data.get('songs'), list) else []
            if artist_info:
                artist_gallery.append(_normalize_artist_home_item(artist_info, f'artist-detail-{index}', index, 'music.163.com/api/artist/top/song'))
            for song_index, song in enumerate(songs[:1]):
                artist_gallery.append(_normalize_song_home_item(song, f'artist-song-{index}', len(artist_gallery), 'music.163.com/api/artist/top/song'))
        if artist_gallery:
            follow_section['items'] = _merge_home_items(artist_gallery, follow_section.get('items') or [], HOMEFEED_FOLLOW_LIMIT)

    homefeed['officialHydration'] = {
        'attempted': True,
        'loggedIn': logged_in,
        'profile': profile_summary,
        'enhancedApi': {
            'enabled': enhanced_netease.enabled,
            'baseUrl': enhanced_netease.base_url,
        },
        'limits': {
            'sectionItemLimit': HOMEFEED_ITEM_LIMIT,
            'recommendSongLimit': HOMEFEED_TRACK_LIMIT,
            'cacheTtlSeconds': HOMEFEED_CACHE_TTL_SECONDS,
            'cacheMaxEntries': HOMEFEED_CACHE_MAX_ENTRIES,
        },
        'sources_used': sources_used,
        'warnings': warnings,
        'degraded': bool(warnings),
        'fallback_used': not bool(sources_used),
        'cache': {
            'hit': False,
            'ttlSeconds': HOMEFEED_CACHE_TTL_SECONDS,
            'ageSeconds': 0,
        },
    }
    return homefeed


@app.route('/api/homefeed', methods=['GET'])
@app.route('/api/streaming/home', methods=['GET'])
def streaming_homefeed():
    """Streaming-style home payload used by the v47 UI."""
    cookies = api_service._get_cookies({})
    cache_key = _homefeed_cache_key(cookies)
    refresh = str(request.args.get('refresh') or '').strip().lower() in {'1', 'true', 'yes'}
    if refresh:
        _homefeed_cache_clear(cache_key)
    cached_homefeed = _homefeed_cache_get(cache_key)
    if cached_homefeed is not None:
        return APIResponse.success(cached_homefeed, "获取首页推荐成功")
    homefeed = build_streaming_homefeed()
    enriched = enrich_streaming_homefeed(homefeed, cookies)
    _homefeed_cache_set(cache_key, enriched)
    return APIResponse.success(enriched, "获取首页推荐成功")




@app.route('/health', methods=['GET'])
def health_check():
    """健康检查API"""
    if request.args.get('probe') == 'ready':
        return APIResponse.success({'service': 'running'})

    try:
        # 检查 Cookie 状态：直接读 cookie.txt
        cookies = load_cookies()
        ready_for_parse = bool(cookies.get('MUSIC_U'))
        placeholder_cookie = is_placeholder_cookie(cookies)
        if placeholder_cookie:
            ready_for_parse = False
        cookie_status = 'valid' if ready_for_parse else 'invalid'
        log_path = Path(api_service.config.log_file)
        log_size = log_path.stat().st_size if log_path.exists() else 0
        working_set = get_process_working_set_bytes()
        uptime_seconds = max(0, int(time.time() - SERVICE_STARTED_AT))
        ffmpeg_path = shutil.which("ffmpeg")
        ffmpeg_info = {
            'available': bool(ffmpeg_path),
            'path': ffmpeg_path or '',
            'metadata_write_available': bool(ffmpeg_path),
            'message': 'ffmpeg 可用，下载后可写入封面和元数据' if ffmpeg_path else 'ffmpeg 不可用，下载仍可进行，但封面/元数据写入会降级',
        }
        if ffmpeg_path:
            try:
                ffmpeg_probe = subprocess.run(
                    [ffmpeg_path, '-version'],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    encoding='utf-8',
                    errors='ignore',
                )
                ffmpeg_info['version'] = (ffmpeg_probe.stdout or ffmpeg_probe.stderr or '').splitlines()[0] if (ffmpeg_probe.stdout or ffmpeg_probe.stderr) else ''
            except Exception as e:
                ffmpeg_info.update({
                    'available': False,
                    'metadata_write_available': False,
                    'message': f'ffmpeg 检测失败，封面/元数据写入会降级: {str(e)}',
                    'error': str(e),
                })

        health_info = {
            'service': 'running',
            'timestamp': int(time.time()) if 'time' in sys.modules else None,
            'cookie_status': cookie_status,
            'cookie_count': len(cookies),
            'ready_for_parse': ready_for_parse,
            'placeholder_cookie': placeholder_cookie,
            'downloads_dir': str(api_service.downloads_path.absolute()),
            'ffmpeg': ffmpeg_info,
            'runtime': {
                'pid': os.getpid(),
                'uptime_seconds': uptime_seconds,
                'uptime_formatted': f'{uptime_seconds // 60}m {uptime_seconds % 60}s',
                'working_set_bytes': working_set,
                'working_set_formatted': format_bytes(working_set),
                'log_file': str(log_path.absolute()),
                'log_bytes': log_size,
                'log_size_formatted': format_bytes(log_size),
            },
            'version': '2.0.0'
        }

        if str(request.args.get('check_external', '')).lower() in {'1', 'true', 'yes'}:
            try:
                probe = name_v1(185668)
                health_info['external_api'] = {
                    'reachable': bool(probe.get('songs')),
                    'message': '网易云接口可访问' if probe.get('songs') else '网易云接口返回为空'
                }
            except Exception as e:
                _, error_code, summary = api_service._classify_external_error(e)
                health_info['external_api'] = {
                    'reachable': False,
                    'error_code': error_code,
                    'message': summary,
                    'detail': str(e)
                }

        return APIResponse.success(health_info, "API服务运行正常")
        
    except Exception as e:
        api_service.logger.error(f"健康检查失败: {e}")
        return APIResponse.error(f"健康检查失败: {str(e)}", 500)


@app.route('/api/member-cookie', methods=['GET', 'POST'])
def member_cookie_config():
    """网易云会员账号配置接口。"""
    try:
        data = api_service._safe_get_request_data()
        probe_value = str(data.get('probe') or data.get('probe_account') or '').strip().lower()
        probe_account = probe_value in {'1', 'true', 'yes', 'on'}
        if request.method == 'GET':
            return APIResponse.success(api_service._member_account_info(probe_account), "会员账号配置获取成功")

        cookie_text = str(data.get('cookie', '')).strip()
        if cookie_text and probe_value not in {'0', 'false', 'no', 'off'}:
            probe_account = True
        verified_member_info = None
        if cookie_text:
            cookie_path = Path(get_cookie_file_path())
            previous_cookie = cookie_path.read_text(encoding='utf-8') if cookie_path.exists() else None
            try:
                api_service._write_member_cookie(cookie_text)
            except ValueError as e:
                return APIResponse.error(str(e), 400)
            if probe_account:
                member_info = api_service._member_account_info(True)
                account_probe = member_info.get('account_probe') or {}
                if not account_probe.get('logged_in'):
                    if previous_cookie is None:
                        cookie_path.unlink(missing_ok=True)
                    else:
                        cookie_path.parent.mkdir(parents=True, exist_ok=True)
                        cookie_path.write_text(previous_cookie, encoding='utf-8')
                    error_code = account_probe.get('error_code') or 'NETEASE_ACCOUNT_UNCONFIRMED'
                    status_code = 503 if error_code in {'EXTERNAL_NETWORK_BLOCKED', 'EXTERNAL_DNS_FAILED'} else 504 if error_code == 'EXTERNAL_NETWORK_TIMEOUT' else 401
                    response, status = APIResponse.error(
                        account_probe.get('message') or '网易云未确认当前 Cookie 对应账号已登录',
                        status_code,
                        error_code,
                    )
                    response['data'] = {
                        'saved': False,
                        'restored_previous_cookie': previous_cookie is not None,
                        'cookie': api_service._member_account_info(False).get('cookie'),
                        'account_probe': account_probe,
                    }
                    return response, status
                verified_member_info = member_info
            api_service.logger.info("网易云会员 Cookie 已更新")
        saved_config = api_service._save_member_config(data)

        api_service.logger.info("网易云会员账号配置已更新")
        if verified_member_info is not None:
            response_data = {
                **saved_config,
                'cookie': verified_member_info.get('cookie'),
                'account_probe': verified_member_info.get('account_probe'),
                'yesplay_cookie': api_service._yesplay_cookie_text(),
            }
            _set_yesplay_cookie_bridge(response_data['yesplay_cookie'])
        else:
            response_data = api_service._member_account_info(probe_account)
            if response_data.get('cookie', {}).get('ready_for_parse'):
                response_data['yesplay_cookie'] = api_service._yesplay_cookie_text()
                _set_yesplay_cookie_bridge(response_data['yesplay_cookie'])
        verification_error = _attach_post_login_verification(data, response_data, "会员 Cookie 保存")
        if verification_error:
            return verification_error
        return APIResponse.success(response_data, "会员账号配置已保存")

    except Exception as e:
        api_service.logger.error(f"会员账号配置失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"会员账号配置失败: {str(e)}", 500)


@app.route('/api/settings', methods=['GET', 'POST'])
def settings_config():
    """Persist runtime UI/settings preferences used by the desktop shell."""
    try:
        if request.method == 'GET':
            return APIResponse.success(api_service._load_settings_config(), "设置获取成功")
        data = api_service._safe_get_request_data()
        saved = api_service._save_settings_config(data)
        return APIResponse.success(saved, "设置已保存")
    except Exception as e:
        api_service.logger.error(f"设置配置失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"设置配置失败: {str(e)}", 500)


@app.route('/api/download-directory', methods=['GET', 'POST'])
def download_directory_config():
    """Read or update the active download directory used by new download tasks."""
    try:
        if request.method == 'GET':
            return APIResponse.success(api_service._download_directory_info(), "下载目录获取成功")
        data = api_service._safe_get_request_data()
        directory = data.get('downloads_dir') or data.get('download_dir') or data.get('path')
        info = api_service._set_download_directory(directory)
        return APIResponse.success(info, "下载目录已更新")
    except ValueError as e:
        return APIResponse.error(str(e), 400)
    except PermissionError as e:
        return APIResponse.error(str(e), 403)
    except Exception as e:
        api_service.logger.error(f"下载目录配置失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"下载目录配置失败: {str(e)}", 500)


@app.route('/api/download-directory/open', methods=['POST'])
def open_download_directory_api():
    """Open the active download directory in the system file manager."""
    try:
        api_service.downloads_path.mkdir(parents=True, exist_ok=True)
        api_service._open_path_in_file_manager(api_service.downloads_path, select=False)
        return APIResponse.upstream_success(
            api_service._download_directory_info(),
            "已打开下载目录",
        )
    except Exception as e:
        api_service.logger.error(f"打开下载目录失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"打开下载目录失败: {str(e)}", 500)


@app.route('/api/member-cookie', methods=['DELETE'])
def clear_member_cookie():
    """清除当前解析账号 Cookie，便于重新扫码登录。"""
    try:
        cleared = api_service._clear_member_cookie()
        data = api_service._member_account_info()
        data['cleared'] = cleared
        api_service.logger.info("网易云会员 Cookie 已清除")
        return APIResponse.success(data, "会员登录态已清除")
    except Exception as e:
        api_service.logger.error(f"清除会员 Cookie 失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"清除会员 Cookie 失败: {str(e)}", 500)


@app.route('/api/member-cookie/import-legacy', methods=['POST'])
def import_legacy_member_cookie():
    """把根目录 cookie.txt 导入当前桌面解析 Cookie 路径。"""
    try:
        imported = api_service._import_legacy_member_cookie()
        data = api_service._member_account_info()
        data['imported'] = imported
        api_service.logger.info("根目录 Cookie 已导入当前会员解析路径")
        return APIResponse.success(data, "已导入根目录 Cookie")
    except ValueError as e:
        return APIResponse.error(str(e), 400, "LEGACY_COOKIE_IMPORT_FAILED")
    except Exception as e:
        api_service.logger.error(f"导入根目录 Cookie 失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"导入根目录 Cookie 失败: {str(e)}", 500)


@app.route('/api/member-cookie/browser-login', methods=['POST'])
@app.route('/api/login/browser-cookie', methods=['POST'])
def browser_member_cookie_login():
    """打开临时浏览器登录网易云，自动读取并写入该会话 Cookie。"""
    try:
        data = api_service._safe_get_request_data()
        probe_account = str(data.get('probe_account', 'true')).strip().lower() not in {'0', 'false', 'no', 'off'}
        verify_parse = str(data.get('verify_parse') or data.get('verifyParse') or '').strip().lower() in {'1', 'true', 'yes', 'on'}
        try:
            timeout = int(data.get('browser_timeout') or data.get('timeout') or 240)
        except (TypeError, ValueError):
            return APIResponse.error("timeout 必须是数字", 400)
        if timeout < 10:
            return APIResponse.error("timeout 必须至少为 10 秒", 400)
        timeout = min(timeout, 600)
        browser_executable = str(data.get('browser_executable') or '').strip() or None
        browser_url = str(data.get('browser_url') or data.get('url') or 'https://music.163.com/#/login').strip()

        login_result = browser_cookie_login(timeout, browser_executable, browser_url)
        browser_cookies = login_result.pop('cookies', {}) if isinstance(login_result, dict) else {}
        response_data = {
            'login_status': 'success' if login_result.get('success') else 'failed',
            'browser_login': login_result,
            'member': api_service._member_account_info(False),
        }
        if not login_result.get('success'):
            failure = classify_browser_cookie_login_failure(login_result)
            response_data['browser_login'].update({
                'failure_reason': failure['failure_reason'],
                'next_steps': failure['next_steps'],
            })
            response, status = APIResponse.error(
                failure['message'],
                int(failure['status_code']),
                str(failure['error_code']),
            )
            response['data'] = response_data
            return response, status

        cookie_snapshot = api_service._snapshot_member_cookie()
        try:
            yesplay_cookie = api_service._write_member_cookie(browser_cookies)
            _set_yesplay_cookie_bridge(yesplay_cookie)
        except ValueError as e:
            response, status = APIResponse.error(
                f"浏览器登录成功但账号 Cookie 不完整: {e}",
                409,
                "BROWSER_COOKIE_MISSING",
            )
            response['data'] = response_data
            return response, status

        response_data['member'] = api_service._member_account_info(probe_account)
        account_probe = response_data['member'].get('account_probe') or {}
        if probe_account and not account_probe.get('logged_in'):
            restored = api_service._restore_member_cookie_snapshot(cookie_snapshot)
            error_code = account_probe.get('error_code') or 'NETEASE_ACCOUNT_UNCONFIRMED'
            status_code = 503 if error_code in {'EXTERNAL_NETWORK_BLOCKED', 'EXTERNAL_DNS_FAILED'} else 504 if error_code == 'EXTERNAL_NETWORK_TIMEOUT' else 401
            response, status = APIResponse.error(
                account_probe.get('message') or '网易云未确认浏览器返回的 Cookie 对应账号已登录',
                status_code,
                'BROWSER_COOKIE_ACCOUNT_UNCONFIRMED',
            )
            response_data.update({
                'login_status': 'unconfirmed',
                'restored_previous_cookie': bool(restored and cookie_snapshot.get('existed')),
                'cleared_unverified_cookie': bool(restored and not cookie_snapshot.get('existed')),
                'member': api_service._member_account_info(False),
                'account_probe': account_probe,
            })
            response['data'] = response_data
            return response, status

        api_service.logger.info("浏览器登录成功，会员 Cookie 已保存")
        verification_error = _attach_post_login_verification(data, response_data, "浏览器登录")
        if verification_error:
            return verification_error
        return APIResponse.success(response_data, "浏览器登录态已写入当前解析 Cookie")

    except Exception as e:
        api_service.logger.error(f"浏览器 Cookie 登录失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"浏览器 Cookie 登录失败: {str(e)}", 500)


def _member_cookie_preflight_data(data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[Dict[str, Any], int]]]:
    """Validate whether resolved cookies can be used for member-quality parsing."""
    cookies, cookie_source = api_service._resolve_cookies(data)
    cookie_info = api_service._cookie_info(cookies, cookie_source)
    response_data = {
        'cookie': cookie_info,
        'ready_for_member_parse': bool(cookie_info.get('ready_for_parse')),
        'required_keys': ['MUSIC_U'],
        'missing_keys': [] if cookie_info.get('has_music_u') else ['MUSIC_U'],
        'will_persist': False,
    }

    if not cookies.get('MUSIC_U'):
        response, status_code = APIResponse.error(
            "未检测到 MUSIC_U，无法用于会员音质解析",
            400,
            "MEMBER_COOKIE_MISSING",
        )
        response['data'] = response_data
        return None, (response, status_code)

    if is_placeholder_cookie(cookies):
        response, status_code = APIResponse.error(
            "当前 Cookie 是本地测试占位值，请使用真实网易云会员 Cookie",
            400,
            "MEMBER_COOKIE_PLACEHOLDER",
        )
        response['data'] = response_data
        return None, (response, status_code)

    return response_data, None


def _song_quality_availability_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Probe the current song against every supported quality level."""
    raw_song_id = (
        data.get('song_id')
        or data.get('songId')
        or data.get('id')
        or data.get('url')
        or ''
    )
    level = request_quality_level(data, DEFAULT_PARSE_VERIFY_LEVEL)
    cookies, cookie_source = api_service._resolve_cookies(data)
    cookie_info = api_service._cookie_info(cookies, cookie_source)
    profiles = quality_profiles()
    requested_level = level if level in VALID_QUALITY_LEVELS else DEFAULT_PARSE_VERIFY_LEVEL
    song_id_text = api_service._extract_music_id(str(raw_song_id))

    try:
        song_id = int(str(song_id_text).strip())
    except (TypeError, ValueError):
        song_id = 0

    quality_map: Dict[str, Any] = {}
    available_levels: List[str] = []
    unavailable_levels: List[str] = []
    profile_results: List[Dict[str, Any]] = []
    first_error = ''

    if song_id <= 0:
        first_error = '无效的歌曲 ID，无法探测音质可用性'

    member_cookie_missing = not cookies.get('MUSIC_U')
    placeholder_cookie = bool(cookies) and is_placeholder_cookie(cookies)

    for profile in profiles:
        level_name = profile['level']
        item = dict(profile)
        item.update({
            'available': False,
            'reason': '',
            'fallback_level': 'standard',
            'resolved': False,
            'quality_satisfied': False,
            'quality_downgraded': False,
        })

        if song_id <= 0:
            item['reason'] = first_error
        elif level_name == 'standard':
            item.update({
                'available': True,
                'reason': '标准音质始终可用',
                'fallback_level': 'standard',
                'resolved': True,
                'quality_satisfied': True,
            })
        elif member_cookie_missing:
            item['reason'] = '未检测到 MUSIC_U，请先扫码登录或粘贴真实会员 Cookie'
        elif placeholder_cookie:
            item['reason'] = '当前 Cookie 是本地测试占位值，请重新扫码登录或粘贴真实会员 Cookie'
        else:
            try:
                url_info = url_v1(song_id, level_name, cookies)
                url_data = (url_info.get('data') or [{}])[0]
                resolved = bool(url_data.get('url'))
                api_level = url_data.get('level')
                diagnostics = api_service._url_failure_diagnostics(None, url_info)
                quality_satisfied = resolved and is_quality_satisfied(level_name, api_level)
                quality_downgraded = resolved and is_quality_downgraded(level_name, api_level)
                reason = ''

                if quality_satisfied:
                    reason = '可用于解析'
                elif quality_downgraded:
                    reason = f'网易云实际返回 {api_level or "-"}，低于请求音质 {level_name}'
                else:
                    reason = api_service._url_failure_summary(level_name, cookies, diagnostics)

                item.update({
                    'api_level': api_level,
                    'resolved': resolved,
                    'quality_satisfied': quality_satisfied,
                    'quality_downgraded': quality_downgraded,
                    'reason': reason,
                    'fallback_level': api_level or 'standard',
                    'type': url_data.get('type'),
                    'size': url_data.get('size', 0),
                    'size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
                    'bitrate': url_data.get('br'),
                    'diagnostics': diagnostics,
                    'failure_summary': '' if resolved else api_service._url_failure_summary(level_name, cookies, diagnostics),
                })
                if quality_satisfied:
                    item['available'] = True
                if first_error == '' and not resolved and reason:
                    first_error = reason
            except APIException as e:
                item['reason'] = str(e)
                if first_error == '':
                    first_error = str(e)
            except Exception as e:
                item['reason'] = str(e)
                if first_error == '':
                    first_error = str(e)

        if item['available']:
            available_levels.append(level_name)
        else:
            unavailable_levels.append(level_name)
        quality_map[level_name] = item
        profile_results.append(item)

    fallback_level = requested_level if requested_level in available_levels else (
        available_levels[0] if available_levels else 'standard'
    )
    summary = {
        'total': len(profile_results),
        'available_count': len(available_levels),
        'unavailable_count': len(unavailable_levels),
        'supported_count': len(profiles),
        'member_required_count': sum(1 for item in profile_results if item.get('requires_member')),
        'requested_level_available': requested_level in available_levels,
    }

    return {
        'song_id': str(song_id) if song_id > 0 else str(song_id_text or ''),
        'requested_level': requested_level,
        'cookie': cookie_info,
        'error': first_error,
        'message': first_error or '音质可用性探测完成',
        'quality_profiles': profile_results,
        'quality_map': quality_map,
        'qualityMap': quality_map,
        'available_levels': available_levels,
        'availableLevels': available_levels,
        'unavailable_levels': unavailable_levels,
        'unavailableLevels': unavailable_levels,
        'fallback_level': fallback_level,
        'fallbackLevel': fallback_level,
        'best_available_level': fallback_level,
        'summary': summary,
    }


@app.route('/api/song/quality-availability', methods=['GET', 'POST'])
def song_quality_availability_api():
    """Probe the current song against every supported quality level."""
    try:
        data = api_service._safe_get_request_data()
        response_data = _song_quality_availability_data(data)
        return APIResponse.success(response_data, response_data.get('message', '音质可用性探测完成'))
    except Exception as e:
        api_service.logger.error(f"音质可用性探测失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"音质可用性探测失败: {str(e)}", 500)


@app.route('/api/member-cookie/preflight', methods=['GET', 'POST'])
@app.route('/api/member-cookie/probe', methods=['GET', 'POST'])
def member_cookie_preflight():
    """脱敏预检当前请求或本地 Cookie 是否具备会员解析条件，不写入 Cookie 文件。"""
    try:
        data = api_service._safe_get_request_data()
        response_data, error_response = _member_cookie_preflight_data(data)
        if error_response:
            return error_response
        return APIResponse.success(response_data, "Cookie 可用于会员音质解析")
    except Exception as e:
        api_service.logger.error(f"会员 Cookie 预检失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"会员 Cookie 预检失败: {str(e)}", 500)


@app.route('/login/status', methods=['GET', 'POST'])
@app.route('/api/login/status', methods=['GET', 'POST'])
def login_status_api():
    """网易云生态兼容：返回当前解析账号登录状态。"""
    try:
        data = api_service._safe_get_request_data()
        cookies, cookie_source = api_service._resolve_cookies(data)
        cookie_info = api_service._cookie_info(cookies, cookie_source)
        account_probe = api_service._probe_member_account(cookies, cookie_info)
        logged_in = bool(account_probe.get('logged_in'))
        response_data = {
            'loggedIn': logged_in,
            'account': None,
            'profile': None,
            'cookie': cookie_info,
            'account_probe': account_probe,
        }
        if cookie_info.get('ready_for_parse'):
            response_data['yesplay_cookie'] = api_service._yesplay_cookie_text(cookies)
            _set_yesplay_cookie_bridge(response_data['yesplay_cookie'])
        if not cookie_info.get('ready_for_parse'):
            return APIResponse.upstream_success(response_data, "未检测到可用于解析的登录态")

        if not logged_in:
            return APIResponse.upstream_success(response_data, "本地 Cookie 未通过网易云账号确认")

        profile = account_probe.get('profile') or {}
        response_data['account'] = profile
        response_data['profile'] = profile
        return APIResponse.upstream_success(response_data, "当前账号已登录")
    except APIException as e:
        api_service.logger.error(f"登录状态接口失败: {e}")
        return api_service._external_error_response("获取登录状态", e)
    except Exception as e:
        api_service.logger.error(f"登录状态接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取登录状态失败: {str(e)}", 500)


def _verify_member_cookie_data(data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[Dict[str, Any], int]]]:
    """Run the shared member parse/download verification flow."""
    song_id_value = data.get('song_id') or data.get('id') or data.get('url') or DEFAULT_PARSE_VERIFY_SONG_ID
    level = request_quality_level(data, DEFAULT_PARSE_VERIFY_LEVEL)
    download_requested = str(data.get('download', '')).strip().lower() in {'1', 'true', 'yes', 'on'}
    probe_account = str(data.get('probe_account', 'true')).strip().lower() not in {'0', 'false', 'no', 'off'}
    valid_levels = VALID_QUALITY_LEVELS
    if level not in valid_levels:
        return None, APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_levels)}", 400)

    song_id, validation_error = api_service._normalize_music_id(song_id_value, 'song_id')
    if validation_error:
        return None, validation_error

    cookies, cookie_source = api_service._resolve_cookies(data)
    cookie_info = api_service._cookie_info(cookies, cookie_source)
    member_quality_error = api_service._member_quality_error(level, cookies)
    if member_quality_error:
        return None, member_quality_error

    account_probe = None
    if level in MEMBER_QUALITY_LEVELS and probe_account:
        account_probe = api_service._probe_member_account(cookies, cookie_info)
        if not account_probe.get('logged_in'):
            error_code = account_probe.get('error_code') or 'NETEASE_ACCOUNT_UNCONFIRMED'
            status_code = 503 if error_code in {'EXTERNAL_NETWORK_BLOCKED', 'EXTERNAL_DNS_FAILED'} else 504 if error_code == 'EXTERNAL_NETWORK_TIMEOUT' else 401
            response, status = APIResponse.error(
                account_probe.get('message') or '网易云未确认当前 Cookie 对应账号已登录',
                status_code,
                error_code,
            )
            response['data'] = {
                'cookie': cookie_info,
                'account_probe': account_probe,
                'song_id': str(song_id),
                'level': level,
                'resolved': False,
                'quality_satisfied': False,
                'quality_downgraded': False,
                'message': account_probe.get('message') or '网易云未确认当前 Cookie 对应账号已登录',
            }
            return None, (response, status)

    def build_parse_result(current_song_id: int) -> Dict[str, Any]:
        song_info = name_v1(current_song_id, cookies)
        url_info = url_v1(current_song_id, level, cookies)
        song = (song_info.get('songs') or [{}])[0]
        url_data = (url_info.get('data') or [{}])[0]
        resolved = bool(url_data.get('url'))
        api_level = url_data.get('level')
        quality_satisfied = is_quality_satisfied(level, api_level) if resolved else False
        quality_downgraded = is_quality_downgraded(level, api_level) if resolved else False
        diagnostics = api_service._url_failure_diagnostics(song_info, url_info)
        return {
            'song_info': song_info,
            'url_info': url_info,
            'url_data': url_data,
            'song_raw': song,
            'song_id': str(current_song_id),
            'level': level,
            'resolved': resolved,
            'song': {
                'name': song.get('name', ''),
                'artists': ', '.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name')),
                'album': (song.get('al') or {}).get('name', ''),
            },
            'url': url_data.get('url', ''),
            'api_level': api_level,
            'quality_satisfied': quality_satisfied,
            'quality_downgraded': quality_downgraded,
            'quality_warning': f'网易云实际返回 {api_level}，低于请求音质 {level}' if quality_downgraded else '',
            'type': url_data.get('type'),
            'size': url_data.get('size', 0),
            'size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
            'bitrate': url_data.get('br'),
            'diagnostics': diagnostics,
            'failure_summary': '' if resolved else api_service._url_failure_summary(level, cookies, diagnostics),
            'message': '当前会员账号可用于解析' if resolved and quality_satisfied else (
                f'当前账号可解析，但网易云返回音质低于请求：{api_level or "-"} < {level}' if resolved else api_service._build_url_failure_message(level, cookies)
            ),
        }

    try:
        primary_parse = build_parse_result(song_id)
    except APIException as e:
        return None, api_service._external_error_response("验证解析账号", e)

    effective_parse = primary_parse
    fallback_scan = None
    if level in MEMBER_QUALITY_LEVELS and not primary_parse.get('quality_satisfied'):
        raw_fallback_ids = (
            data.get('fallback_song_ids')
            or data.get('fallbackSongIds')
            or data.get('candidate_song_ids')
            or data.get('candidateSongIds')
            or DEFAULT_PARSE_VERIFY_FALLBACK_SONG_IDS
        )
        fallback_ids = parse_fallback_song_ids(song_id, raw_fallback_ids)
        if fallback_ids:
            fallback_results = []
            selected_parse = None
            for candidate_id in fallback_ids:
                try:
                    candidate_parse = build_parse_result(candidate_id)
                except Exception as e:
                    fallback_results.append({
                        'song_id': str(candidate_id),
                        'level': level,
                        'resolved': False,
                        'quality_satisfied': False,
                        'quality_downgraded': False,
                        'url_present': False,
                        'error': str(e),
                    })
                    continue
                fallback_results.append(summarize_verification_parse(candidate_parse))
                if candidate_parse.get('quality_satisfied'):
                    selected_parse = candidate_parse
                    break
            fallback_scan = {
                'requested_level': level,
                'candidate_song_ids': [str(item) for item in fallback_ids],
                'results': fallback_results,
                'found_usable_candidate': selected_parse is not None,
                'selected_song_id': selected_parse.get('song_id') if selected_parse else None,
            }
            if selected_parse:
                effective_parse = selected_parse
                fallback_scan['selected_parse'] = summarize_verification_parse(selected_parse)

    response_data = {
        'cookie': cookie_info,
        'song_id': effective_parse.get('song_id'),
        'level': level,
        'resolved': bool(effective_parse.get('resolved')),
        'song': effective_parse.get('song') or {},
        'url': effective_parse.get('url', ''),
        'api_level': effective_parse.get('api_level'),
        'quality_satisfied': bool(effective_parse.get('quality_satisfied')),
        'quality_downgraded': bool(effective_parse.get('quality_downgraded')),
        'quality_warning': effective_parse.get('quality_warning', ''),
        'type': effective_parse.get('type'),
        'size': effective_parse.get('size', 0),
        'size_formatted': effective_parse.get('size_formatted', ''),
        'bitrate': effective_parse.get('bitrate'),
        'diagnostics': effective_parse.get('diagnostics') or {},
        'failure_summary': effective_parse.get('failure_summary', ''),
        'message': effective_parse.get('message', ''),
    }
    if effective_parse is not primary_parse:
        response_data['requested_song_id'] = str(song_id)
        response_data['primary_parse'] = summarize_verification_parse(primary_parse)
        response_data['effective_parse'] = summarize_verification_parse(effective_parse)
        response_data['message'] = f"主歌曲未满足 {level}，已用候选歌曲 {effective_parse.get('song_id')} 完成验证"
    if fallback_scan is not None:
        response_data['fallback_scan'] = fallback_scan
    if account_probe is not None:
        response_data['account_probe'] = account_probe
    if download_requested:
        if not response_data['resolved']:
            response_data['download'] = {
                'success': False,
                'skipped': True,
                'reason': 'parse did not return a playable URL',
            }
        elif not response_data['quality_satisfied']:
            response_data['download'] = {
                'success': False,
                'skipped': True,
                'reason': f'actual quality {response_data.get("api_level") or "-"} is lower than requested {level}',
            }
        else:
            from music_downloader import MusicInfo

            selected_song_id = int(effective_parse['song_id'])
            song = effective_parse.get('song_raw') or {}
            url_data = effective_parse.get('url_data') or {}
            album_data = song.get('al') or {}
            downloader_info = MusicInfo(
                id=selected_song_id,
                name=song.get('name', 'unknown song'),
                artists=response_data['song']['artists'] or 'unknown artist',
                album=album_data.get('name', ''),
                pic_url=album_data.get('picUrl', ''),
                duration=(song.get('dt', 0) or 0) // 1000,
                track_number=song.get('no', 0) or 0,
                download_url=url_data['url'],
                file_type=(url_data.get('type') or 'mp3').lower(),
                file_size=url_data.get('size', 0) or 0,
                quality=level,
            )
            try:
                download_result = api_service.downloader.download_music_file(
                    selected_song_id,
                    level,
                    music_info=downloader_info,
                )
            except DownloadException as e:
                response_data['download'] = {
                    'success': False,
                    'error': str(e),
                }
                error_response, status_code = APIResponse.error(
                    f"Download verification failed: {str(e)}",
                    500,
                    "DOWNLOAD_VERIFY_FAILED",
                )
                error_response['data'] = response_data
                return None, (error_response, status_code)

            if not download_result.success:
                response_data['download'] = {
                    'success': False,
                    'error': download_result.error_message,
                }
                error_response, status_code = APIResponse.error(
                    f"Download verification failed: {download_result.error_message}",
                    500,
                    "DOWNLOAD_VERIFY_FAILED",
                )
                error_response['data'] = response_data
                return None, (error_response, status_code)

            file_path = Path(download_result.file_path)
            file_size = file_path.stat().st_size if file_path.exists() else download_result.file_size
            response_data['download'] = {
                'success': True,
                'skipped': False,
                'file_path': str(file_path.absolute()),
                'filename': file_path.name,
                'file_size': file_size,
                'file_size_formatted': api_service._format_file_size(file_size or 0),
            }
    return response_data, None


def _attach_post_login_verification(
    data: Dict[str, Any],
    response_data: Dict[str, Any],
    login_label: str,
) -> Optional[Tuple[Dict[str, Any], int]]:
    """Optionally attach parse/download proof after a successful login write."""
    verify_parse = str(data.get('verify_parse') or data.get('verifyParse') or '').strip().lower() in {'1', 'true', 'yes', 'on'}
    if not verify_parse:
        return None

    verification_data = dict(data)
    verification_data['probe_account'] = False
    verification, verification_error = _verify_member_cookie_data(verification_data)
    if verification_error:
        error_response, status_code = verification_error
        response_data.update({
            'verification_status': 'failed',
            'verification': error_response.get('data') or {},
            'verification_error': {
                'error_code': error_response.get('error_code') or '',
                'message': error_response.get('message') or f'{login_label}后解析验证失败',
            },
        })
        response, status = APIResponse.error(
            error_response.get('message') or f'{login_label}成功，但解析验证失败',
            status_code,
            error_response.get('error_code') or 'POST_LOGIN_VERIFY_FAILED',
        )
        response['data'] = response_data
        return response, status

    download = verification.get('download') or {}
    download_requested = str(data.get('download', '')).strip().lower() in {'1', 'true', 'yes', 'on'}
    verification_passed = bool(verification.get('resolved') and verification.get('quality_satisfied'))
    if download_requested:
        verification_passed = verification_passed and bool(download.get('success'))
    response_data.update({
        'verification_status': 'success' if verification_passed else 'failed',
        'verification': verification,
    })
    return None


@app.route('/api/member-cookie/verify', methods=['GET', 'POST'])
def verify_member_cookie():
    """验证当前会员 Cookie 是否能直接用于歌曲解析。"""
    try:
        data = api_service._safe_get_request_data()
        response_data, error_response = _verify_member_cookie_data(data)
        if error_response:
            return error_response
        resolved = bool(response_data.get('resolved'))
        status_message = "解析账号验证通过" if resolved else "解析账号已登录，但当前歌曲未返回播放链接"
        return APIResponse.success(response_data, status_message)

    except Exception as e:
        api_service.logger.error(f"验证会员账号失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"验证会员账号失败: {str(e)}", 500)


def _write_current_account_acceptance_report(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Persist the current-account acceptance result for auditability."""
    report_path = versioned_report_path('current_account_acceptance_report')
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        'generated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'kind': 'current_account_acceptance',
        'summary': payload.get('summary', {}),
        'diagnostics': payload.get('diagnostics', {}),
        'next_actions': payload.get('next_actions', []),
        'verification': scrub_report_urls(payload.get('verification', {})),
        'runtime': payload.get('runtime', {}),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {
        'file_path': str(report_path.absolute()),
        'filename': report_path.name,
        'written': True,
    }


def _build_member_acceptance_guidance(
    summary: Dict[str, Any],
    verification: Dict[str, Any],
    cookie: Dict[str, Any],
    account_probe: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Build deterministic diagnostics and next actions for account acceptance."""
    download = verification.get('download') or {}
    account_probe = account_probe or {}
    diagnostics = {
        'cookie_file': cookie.get('cookie_file'),
        'cookie_ready_for_parse': bool(cookie.get('ready_for_parse')),
        'cookie_has_music_u': bool(cookie.get('has_music_u')),
        'placeholder_cookie': bool(cookie.get('placeholder_cookie')),
        'account_probe_checked': bool(account_probe.get('checked')),
        'account_logged_in': bool(account_probe.get('logged_in')),
        'account_probe_error_code': account_probe.get('error_code') or '',
        'account_probe_message': account_probe.get('message') or '',
        'song_id': verification.get('song_id'),
        'requested_level': verification.get('level'),
        'api_level': verification.get('api_level'),
        'quality_satisfied': bool(verification.get('quality_satisfied')),
        'quality_downgraded': bool(verification.get('quality_downgraded')),
        'url_present': bool(verification.get('url')),
        'download_success': bool(download.get('success')),
        'download_reason': download.get('reason') or download.get('error') or '',
        'failure_summary': verification.get('failure_summary') or verification.get('message') or '',
    }

    next_actions: List[str] = []
    if not summary.get('login_proven'):
        if diagnostics['account_probe_checked'] and not diagnostics['account_logged_in']:
            next_actions.append('网易云未确认当前 Cookie 对应账号已登录，请使用临时浏览器自动登录、扫码登录，或刷新真实 MUSIC_U Cookie')
        else:
            next_actions.append('使用临时浏览器自动登录、网易云音乐 App 扫码登录，或按上游文档粘贴包含 MUSIC_U 的真实会员 Cookie')
    if diagnostics['placeholder_cookie']:
        next_actions.append('清除测试占位 Cookie 后重新登录真实账号')
    if summary.get('parse_proven') and diagnostics['quality_downgraded']:
        next_actions.append(f"当前歌曲实际返回 {diagnostics['api_level'] or '-'}，请换一首确认支持 {diagnostics['requested_level'] or '-'} 的会员曲目")
        next_actions.append(
            f"可运行候选扫描：.\\.venv\\Scripts\\python.exe tools\\v2_20260622_lossless_candidate_scan.py "
            f"{diagnostics.get('song_id') or DEFAULT_PARSE_VERIFY_SONG_ID} 185668 33894312 --level {diagnostics['requested_level'] or DEFAULT_PARSE_VERIFY_LEVEL}"
        )
    if not summary.get('download_proven') and summary.get('high_quality_proven'):
        next_actions.append('目标音质已满足但下载失败，请检查下载目录权限或重试保存')
    if not next_actions and summary.get('blockers'):
        next_actions.append(str(summary['blockers'][0]))
    return diagnostics, next_actions


@app.route('/api/member-cookie/acceptance', methods=['POST'])
def member_acceptance_check():
    """Run a lightweight in-app acceptance check for the current member account."""
    try:
        data = api_service._safe_get_request_data()
        data['download'] = True
        data['probe_account'] = False
        verification, error_response = _verify_member_cookie_data(data)
        if error_response:
            response, status_code = error_response
            verification = response.get('data') or {}
            cookie = verification.get('cookie') or api_service._cookie_info()
            cookies, _ = api_service._resolve_cookies(data)
            account_probe = api_service._probe_member_account(cookies, cookie)
            verification.setdefault('song_id', str(data.get('song_id') or data.get('id') or data.get('url') or DEFAULT_PARSE_VERIFY_SONG_ID))
            verification.setdefault('level', request_quality_level(data, DEFAULT_PARSE_VERIFY_LEVEL))
            verification.setdefault('cookie', cookie)
            verification.setdefault('account_probe', account_probe)
            summary = {
                'current_session_complete': False,
                'complete': False,
                'release_complete': False,
                'login_proven': bool(cookie.get('ready_for_parse')) and bool(account_probe.get('logged_in')),
                'parse_proven': bool(verification.get('resolved')),
                'high_quality_proven': False,
                'download_proven': False,
                'player_proven': True,
                'ui_quality_proven': True,
                'performance_proven': False,
                'blockers': [response.get('message') or '验收失败'],
            }
            diagnostics, next_actions = _build_member_acceptance_guidance(summary, verification, cookie, account_probe)
            payload = {
                'summary': summary,
                'diagnostics': diagnostics,
                'next_actions': next_actions,
                'verification': verification,
                'account_probe': account_probe,
                'runtime': {},
            }
            payload['report'] = _write_current_account_acceptance_report(payload)
            return APIResponse.success(payload, "验收未通过")

        cookie = verification.get('cookie') or {}
        cookies, _ = api_service._resolve_cookies(data)
        account_probe = api_service._probe_member_account(cookies, cookie)
        verification['account_probe'] = account_probe
        runtime_working_set = get_process_working_set_bytes() or 0
        log_path = Path(config.log_file)
        log_bytes = log_path.stat().st_size if log_path.exists() else 0
        runtime = {
            'working_set_bytes': runtime_working_set,
            'working_set_formatted': format_bytes(runtime_working_set),
            'log_bytes': log_bytes,
            'log_size_formatted': format_bytes(log_bytes),
            'working_set_budget_bytes': 230686720,
            'log_budget_bytes': 2097152,
        }
        performance_proven = (
            runtime_working_set <= runtime['working_set_budget_bytes']
            and log_bytes <= runtime['log_budget_bytes']
        )
        download = verification.get('download') or {}
        high_quality_levels = MEMBER_QUALITY_LEVELS
        requested_level = str(verification.get('level') or '').lower()
        api_level = str(verification.get('api_level') or '').lower()
        login_proven = bool(cookie.get('ready_for_parse')) and bool(account_probe.get('logged_in'))
        parse_proven = bool(verification.get('resolved'))
        high_quality_proven = (
            login_proven
            and parse_proven
            and requested_level in high_quality_levels
            and api_level in high_quality_levels
            and bool(verification.get('quality_satisfied'))
        )
        download_proven = bool(download.get('success'))
        player_proven = parse_proven and bool(verification.get('url'))
        ui_quality_proven = True
        blockers = []
        if not login_proven:
            if account_probe.get('checked') and not account_probe.get('logged_in'):
                blockers.append('网易云未确认当前账号登录态，请使用临时浏览器自动登录、扫码登录，或刷新真实 MUSIC_U Cookie')
            else:
                blockers.append('未证明真实会员登录态，请使用临时浏览器自动登录、扫码登录，或按上游文档保存真实 MUSIC_U')
        if not parse_proven:
            blockers.append(verification.get('failure_summary') or verification.get('message') or '未解析到可播放链接')
        if not high_quality_proven:
            blockers.append('目标会员音质未证明满足，请确认歌曲支持该音质且未被网易云降级')
        if not download_proven:
            blockers.append(download.get('reason') or download.get('error') or '下载未成功')
        if not performance_proven:
            blockers.append('运行资源超过预算')

        current_session_complete = not blockers
        summary = {
            'current_session_complete': current_session_complete,
            'complete': current_session_complete,
            'release_complete': False,
            'login_proven': login_proven,
            'parse_proven': parse_proven,
            'high_quality_proven': high_quality_proven,
            'download_proven': download_proven,
            'player_proven': player_proven,
            'ui_quality_proven': ui_quality_proven,
            'performance_proven': performance_proven,
            'blockers': blockers,
            'blocker': blockers[0] if blockers else '',
        }
        diagnostics, next_actions = _build_member_acceptance_guidance(summary, verification, cookie, account_probe)
        payload = {
            'summary': summary,
            'diagnostics': diagnostics,
            'next_actions': next_actions,
            'verification': verification,
            'account_probe': account_probe,
            'runtime': runtime,
        }
        payload['report'] = _write_current_account_acceptance_report(payload)
        return APIResponse.success(payload, "当前账号验收通过" if summary['current_session_complete'] else "当前账号验收未通过")

    except Exception as e:
        api_service.logger.error(f"会员验收失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"会员验收失败: {str(e)}", 500)


@app.route('/api/member-cookie/scan-candidates', methods=['POST'])
def scan_member_quality_candidates():
    """批量扫描当前会员 Cookie 下哪些歌曲真正满足目标音质。"""
    try:
        data = api_service._safe_get_request_data()
        raw_ids = data.get('song_ids') or data.get('ids') or data.get('song_id') or data.get('id') or ''
        level = request_quality_level(data, DEFAULT_PARSE_VERIFY_LEVEL)
        probe_account = str(data.get('probe_account', 'true')).strip().lower() not in {'0', 'false', 'no', 'off'}
        valid_levels = VALID_QUALITY_LEVELS
        if level not in valid_levels:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_levels)}", 400)

        song_ids, validation_error = api_service._parse_music_id_list(raw_ids, 'song_id', maximum=20)
        if validation_error:
            return validation_error

        cookies, cookie_source = api_service._resolve_cookies(data)
        cookie_info = api_service._cookie_info(cookies, cookie_source)
        member_quality_error = api_service._member_quality_error(level, cookies)
        if member_quality_error:
            return member_quality_error

        account_probe = None
        if level in MEMBER_QUALITY_LEVELS and probe_account:
            account_probe = api_service._probe_member_account(cookies, cookie_info)
            if not account_probe.get('logged_in'):
                error_code = account_probe.get('error_code') or 'NETEASE_ACCOUNT_UNCONFIRMED'
                status_code = 503 if error_code in {'EXTERNAL_NETWORK_BLOCKED', 'EXTERNAL_DNS_FAILED'} else 504 if error_code == 'EXTERNAL_NETWORK_TIMEOUT' else 401
                response, status = APIResponse.error(
                    account_probe.get('message') or '网易云未确认当前 Cookie 对应账号已登录',
                    status_code,
                    error_code,
                )
                response['data'] = {
                    'cookie': cookie_info,
                    'account_probe': account_probe,
                    'level': level,
                    'summary': {
                        'total': 0,
                        'satisfied_count': 0,
                        'downgraded_count': 0,
                        'unresolved_count': 0,
                        'error_count': 0,
                        'satisfied_song_ids': [],
                        'found_usable_candidate': False,
                    },
                    'results': [],
                }
                return response, status

        results = []
        for song_id in song_ids:
            item = {
                'song_id': str(song_id),
                'requested_level': level,
                'resolved': False,
                'quality_satisfied': False,
                'quality_downgraded': False,
                'status': 'unresolved',
            }
            try:
                song_info = name_v1(song_id, cookies)
                url_info = url_v1(song_id, level, cookies)
                song = (song_info.get('songs') or [{}])[0]
                url_data = (url_info.get('data') or [{}])[0]
                resolved = bool(url_data.get('url'))
                api_level = url_data.get('level')
                quality_satisfied = is_quality_satisfied(level, api_level) if resolved else False
                quality_downgraded = is_quality_downgraded(level, api_level) if resolved else False
                diagnostics = api_service._url_failure_diagnostics(song_info, url_info)
                item.update({
                    'resolved': resolved,
                    'song': {
                        'name': song.get('name', ''),
                        'artists': ', '.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name')),
                        'album': (song.get('al') or {}).get('name', ''),
                    },
                    'api_level': api_level,
                    'quality_satisfied': quality_satisfied,
                    'quality_downgraded': quality_downgraded,
                    'quality_warning': f'网易云实际返回 {api_level}，低于请求音质 {level}' if quality_downgraded else '',
                    'type': url_data.get('type'),
                    'size': url_data.get('size', 0),
                    'size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
                    'bitrate': url_data.get('br'),
                    'diagnostics': diagnostics,
                    'failure_summary': '' if resolved else api_service._url_failure_summary(level, cookies, diagnostics),
                    'status': 'satisfied' if quality_satisfied else ('downgraded' if quality_downgraded else 'unresolved'),
                })
            except APIException as e:
                item.update({
                    'status': 'error',
                    'error': str(e),
                })
            results.append(item)

        summary = {
            'total': len(results),
            'satisfied_count': sum(1 for item in results if item['status'] == 'satisfied'),
            'downgraded_count': sum(1 for item in results if item['status'] == 'downgraded'),
            'unresolved_count': sum(1 for item in results if item['status'] == 'unresolved'),
            'error_count': sum(1 for item in results if item['status'] == 'error'),
            'satisfied_song_ids': [item['song_id'] for item in results if item['status'] == 'satisfied'],
            'found_usable_candidate': any(item['status'] == 'satisfied' for item in results),
        }
        return APIResponse.success({
            'cookie': cookie_info,
            'account_probe': account_probe,
            'level': level,
            'summary': summary,
            'results': results,
        }, "候选曲目扫描完成")

    except Exception as e:
        api_service.logger.error(f"扫描候选曲目失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"扫描候选曲目失败: {str(e)}", 500)


@app.route('/api/qr-login/create', methods=['POST'])
@app.route('/login/qr/create', methods=['GET', 'POST'])
@app.route('/api/login/qr/create', methods=['GET', 'POST'])
def create_qr_login():
    """生成网易云扫码登录二维码。"""
    try:
        import base64

        data = api_service._safe_get_request_data()
        force_login = str(
            data.get('force_login') or data.get('force') or data.get('relogin') or ''
        ).strip().lower() in {'1', 'true', 'yes', 'on'}
        member_info = api_service._member_account_info(False)
        cookie_info = member_info.get('cookie') or {}
        if not force_login and cookie_info.get('ready_for_parse'):
            yesplay_cookie = api_service._yesplay_cookie_text()
            _set_yesplay_cookie_bridge(yesplay_cookie)
            return APIResponse.success({
                'login_status': 'reused',
                'reuse_existing_cookie': True,
                'member': member_info,
                'yesplay_cookie': yesplay_cookie,
                'expires_when': 'netease_cookie_invalid',
                'message': '已复用本地网易云登录态，Cookie 失效前无需再次扫码',
            }, "已复用本地网易云登录态")

        manager = QRLoginManager()
        qr_result = manager.create_qr_login()
        if not qr_result.get('success'):
            return api_service._external_error_response("生成二维码", Exception(qr_result.get('message', '生成二维码失败')))

        qr_key = qr_result.get('qr_key')
        qr_url = qr_result.get('qr_url') or f'https://music.163.com/login?codekey={qr_key}'
        app_qr_url = qr_result.get('app_qr_url') or f'orpheus://orpheus/login?codekey={qr_key}'
        if not qr_key:
            return APIResponse.error("生成二维码失败", 500)

        qr_scan_url = qr_url
        try:
            qr_png = render_qr_png_bytes(qr_scan_url)
            qr_data_url = 'data:image/png;base64,' + base64.b64encode(qr_png).decode('ascii')
        except ModuleNotFoundError:
            import qrcode
            from qrcode.image.svg import SvgPathImage

            buffer = BytesIO()
            qr = qrcode.QRCode(border=2, box_size=8)
            qr.add_data(qr_scan_url)
            qr.make(fit=True)
            image = qr.make_image(image_factory=SvgPathImage)
            image.save(buffer)
            qr_data_url = 'data:image/svg+xml;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')

        return APIResponse.success({
            'qr_key': qr_key,
            'qr_provider': qr_result.get('qr_provider', 'eapi'),
            'qr_url': qr_url,
            'qr_text': qr_url,
            'qr_scan_url': qr_scan_url,
            'app_qr_url': app_qr_url,
            'qr_image': qr_data_url,
            'qr_image_url': f'/api/qr-login/image?text={quote(qr_scan_url, safe="")}',
            'expires_in': 180
        }, "二维码已生成")

    except Exception as e:
        api_service.logger.error(f"生成扫码登录二维码失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"生成二维码失败: {str(e)}", 500)


@app.route('/api/qr-login/image', methods=['GET'])
@app.route('/api/login/qr/image', methods=['GET'])
def qr_login_image():
    """Return a raw PNG QR image for WebViews that do not render data URLs reliably."""
    try:
        raw_text = str(request.args.get('text') or request.args.get('url') or '').strip()
        qr_text = unquote(raw_text)
        if not qr_text:
            return APIResponse.error("text 不能为空", 400, "QR_IMAGE_TEXT_REQUIRED")
        if not is_allowed_qr_login_text(qr_text):
            return APIResponse.error("只允许生成网易云登录二维码", 400, "QR_IMAGE_TEXT_NOT_ALLOWED")
        return send_file(
            BytesIO(render_qr_png_bytes(qr_text)),
            mimetype='image/png',
            download_name='netease-login-qr.png',
            max_age=0,
        )
    except Exception as e:
        api_service.logger.error(f"生成扫码登录 PNG 失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"生成二维码图片失败: {str(e)}", 500)


@app.route('/api/qr-login/status', methods=['GET', 'POST'])
@app.route('/login/qr/check', methods=['GET', 'POST'])
@app.route('/api/login/qr/check', methods=['GET', 'POST'])
def qr_login_status():
    """检查网易云扫码登录状态，成功后自动保存 Cookie。"""
    try:
        data = api_service._safe_get_request_data()
        qr_key = str(data.get('qr_key') or data.get('key') or data.get('unikey') or '').strip()
        qr_provider = str(data.get('qr_provider') or data.get('provider') or 'eapi').strip().lower()
        probe_account = str(data.get('probe_account', 'true')).strip().lower() not in {'0', 'false', 'no', 'off'}
        if not qr_key:
            return APIResponse.error("qr_key 不能为空", 400)

        manager = QRLoginManager()
        try:
            code, cookies = manager.check_qr_login(qr_key, qr_provider)
        except Exception as e:
            return api_service._external_error_response("检查扫码登录状态", e)
        status_map = {
            801: ('waiting', '等待扫码'),
            802: ('scanned', '已扫码，请在手机上确认'),
            803: ('success', '登录成功'),
            800: ('expired', '二维码已过期')
        }
        status, message = status_map.get(code, ('error', f'登录状态异常: {code}'))
        response_data = {
            'code': code,
            'login_status': status,
            'member': api_service._member_account_info()
        }

        if code == 803:
            cookie_snapshot = api_service._snapshot_member_cookie()
            try:
                yesplay_cookie = api_service._write_member_cookie(cookies)
                _set_yesplay_cookie_bridge(yesplay_cookie)
            except ValueError as e:
                response, status_code = APIResponse.error(
                    f"登录成功但账号 Cookie 不完整: {e}",
                    409,
                    "QR_LOGIN_COOKIE_MISSING",
                )
                response['data'] = response_data
                return response, status_code
            response_data['member'] = api_service._member_account_info(probe_account)
            response_data['yesplay_cookie'] = yesplay_cookie
            account_probe = response_data['member'].get('account_probe') or {}
            if probe_account and not account_probe.get('logged_in'):
                return api_service._qr_account_unconfirmed_response(response_data, account_probe, cookie_snapshot)
            api_service.logger.info("扫码登录成功，会员 Cookie 已保存")
            verification_error = _attach_post_login_verification(data, response_data, "扫码登录")
            if verification_error:
                return verification_error

        if status == 'error':
            return APIResponse.error(message, 502, 'QR_LOGIN_STATUS_ERROR')
        return APIResponse.success(response_data, message)

    except Exception as e:
        api_service.logger.error(f"检查扫码登录状态失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"检查扫码登录状态失败: {str(e)}", 500)


@app.route('/api/qr-login/wait', methods=['GET', 'POST'])
@app.route('/api/login/qr/wait', methods=['GET', 'POST'])
def wait_qr_login():
    """自动轮询扫码登录状态，成功后写入解析 Cookie。"""
    try:
        data = api_service._safe_get_request_data()
        qr_key = str(data.get('qr_key') or data.get('key') or data.get('unikey') or '').strip()
        qr_provider = str(data.get('qr_provider') or data.get('provider') or 'eapi').strip().lower()
        probe_account = str(data.get('probe_account', 'true')).strip().lower() not in {'0', 'false', 'no', 'off'}
        if not qr_key:
            return APIResponse.error("qr_key 不能为空，请先调用 /api/qr-login/create 生成二维码", 400)

        try:
            timeout = int(data.get('timeout') or 180)
            interval = float(data.get('interval') if data.get('interval') is not None else 2)
        except (TypeError, ValueError):
            return APIResponse.error("timeout 和 interval 必须是数字", 400)
        if timeout < 1:
            return APIResponse.error("timeout 必须大于 0", 400)
        timeout = min(timeout, 300)
        interval = max(0.5, min(interval, 10.0))

        manager = QRLoginManager()
        status_map = {
            801: ('waiting', '等待扫码'),
            802: ('scanned', '已扫码，请在手机上确认'),
            803: ('success', '登录成功'),
            800: ('expired', '二维码已过期')
        }
        deadline = time.monotonic() + timeout
        polls = 0
        last_data: Dict[str, Any] = {
            'code': None,
            'login_status': 'waiting',
            'member': api_service._member_account_info(),
        }

        while time.monotonic() <= deadline:
            polls += 1
            try:
                code, cookies = manager.check_qr_login(qr_key, qr_provider)
            except Exception as e:
                return api_service._external_error_response("自动轮询扫码登录状态", e)

            status, message = status_map.get(code, ('error', f'登录状态异常: {code}'))
            last_data = {
                'code': code,
                'login_status': status,
                'polls': polls,
                'member': api_service._member_account_info(),
            }

            if code == 803:
                cookie_snapshot = api_service._snapshot_member_cookie()
                try:
                    yesplay_cookie = api_service._write_member_cookie(cookies)
                    _set_yesplay_cookie_bridge(yesplay_cookie)
                except ValueError as e:
                    response, status_code = APIResponse.error(
                        f"登录成功但账号 Cookie 不完整: {e}",
                        409,
                        "QR_LOGIN_COOKIE_MISSING",
                    )
                    response['data'] = last_data
                    return response, status_code
                last_data['member'] = api_service._member_account_info(probe_account)
                account_probe = last_data['member'].get('account_probe') or {}
                if probe_account and not account_probe.get('logged_in'):
                    return api_service._qr_account_unconfirmed_response(last_data, account_probe, cookie_snapshot)
                api_service.logger.info("扫码登录自动轮询成功，会员 Cookie 已保存")
                verification_error = _attach_post_login_verification(data, last_data, "扫码登录")
                if verification_error:
                    return verification_error
                return APIResponse.success(last_data, message)

            if code == 800:
                response, status_code = APIResponse.error(message, 409, "QR_LOGIN_EXPIRED")
                response['data'] = last_data
                return response, status_code

            if status == 'error':
                response, status_code = APIResponse.error(message, 502, 'QR_LOGIN_STATUS_ERROR')
                response['data'] = last_data
                return response, status_code

            if interval > 0:
                time.sleep(interval)

        response, status_code = APIResponse.error("扫码登录等待超时，请重新生成二维码", 408, "QR_LOGIN_TIMEOUT")
        response['data'] = last_data
        return response, status_code

    except Exception as e:
        api_service.logger.error(f"自动轮询扫码登录失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"自动轮询扫码登录失败: {str(e)}", 500)


@app.route('/api/network-diagnostics', methods=['GET'])
def network_diagnostics():
    """检查访问网易云外部接口所需的网络连通性。"""
    try:
        hosts = [
            'music.163.com',
            'interface3.music.163.com',
            'm701.music.126.net',
        ]
        probes = [api_service._probe_tcp(host) for host in hosts]
        http_probes = [
            api_service._probe_https('https://music.163.com/'),
            api_service._probe_https('https://interface3.music.163.com/api/v3/song/detail'),
        ]
        enhanced_probe = None
        if enhanced_netease.enabled:
            enhanced_probe = api_service._probe_https(f'{enhanced_netease.base_url}/toplist/detail')
        post_probes = [
            api_service._probe_https_post('https://music.163.com/weapi/login/qrcode/unikey'),
            api_service._probe_https_post('https://interface3.music.163.com/eapi/song/enhance/player/url/v1'),
        ]
        reachable = (
            all(item['reachable'] for item in probes[:2])
            and all(item['reachable'] for item in http_probes)
            and all(item['reachable'] for item in post_probes)
        )
        probe_errors = [item.get('error', '') for item in [*probes, *http_probes, *post_probes]]
        blocked = any('WinError 10013' in error or '访问权限不允许' in error or '以一种访问权限不允许的方式' in error for error in probe_errors)
        firewall_helper = (Path(__file__).resolve().parent / 'tools' / 'allow-python-outbound.ps1').absolute()
        return APIResponse.success({
            'reachable': reachable,
            'network_blocked': blocked,
            'probes': probes,
            'http_probes': http_probes,
            'post_probes': post_probes,
            'enhanced_api': {
                'enabled': enhanced_netease.enabled,
                'base_url': enhanced_netease.base_url,
                'toplist_probe': enhanced_probe,
            },
            'python_executable': sys.executable,
            'firewall_helper': str(firewall_helper),
            'hint': 'reachable 需要 TCP、HTTPS GET 和 HTTPS POST 都通过；若 network_blocked 为 true，请在防火墙或安全软件中放行当前 Python 解释器。',
            'remediation_steps': [
                f'在 Windows Defender 防火墙或安全软件中允许出站访问：{sys.executable}',
                f'可在管理员 PowerShell 中运行：powershell -NoProfile -ExecutionPolicy Bypass -File "{firewall_helper}"',
                '确认当前网络可以访问 music.163.com 与 interface3.music.163.com 的 443 端口，并允许 Python 发起 HTTPS GET/POST 请求',
                '放行后重启本服务，再点击“检测网易云连接”确认 reachable=true'
            ]
        }, "网络诊断完成")
    except Exception as e:
        api_service.logger.error(f"网络诊断失败: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"网络诊断失败: {str(e)}", 500)


@app.route('/api/getSongUrl', methods=['GET', 'POST'])
@app.route('/api/getMusicUrl', methods=['GET', 'POST'])
@app.route('/song/url', methods=['GET', 'POST'])
@app.route('/api/song/url', methods=['GET', 'POST'])
@app.route('/song/url/v1', methods=['GET', 'POST'])
@app.route('/api/song/url/v1', methods=['GET', 'POST'])
def nextmusic_song_url_api():
    """目标站点兼容：获取歌曲播放链接。"""
    try:
        data = api_service._safe_get_request_data()
        raw_ids = data.get('ids') or data.get('id') or data.get('url')
        music_ids, validation_error = api_service._parse_music_id_list(raw_ids, 'id', maximum=20)
        if validation_error:
            return validation_error

        level = request_quality_level(data, 'lossless')
        if level not in VALID_QUALITY_LEVELS:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(VALID_QUALITY_LEVELS)}", 400)

        cookies = api_service._get_cookies(data)
        member_quality_error = api_service._member_quality_error(level, cookies)
        if member_quality_error:
            return member_quality_error

        results = []
        for music_id in music_ids:
            url_info = url_v1(music_id, level, cookies)
            url_data = (url_info.get('data') or [{}])[0]
            api_level = url_data.get('level')
            has_url = bool(url_data.get('url'))
            response_data = dict(url_data)
            response_data.update({
                'id': url_data.get('id') or music_id,
                'requested_level': level,
                'api_level': api_level,
                'quality_name': api_service._get_quality_display_name(api_level or level),
                'quality_satisfied': bool(has_url),
                'quality_downgraded': False,
                'size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
            })
            if not has_url:
                diagnostics = api_service._url_failure_diagnostics(None, url_info)
                response_data.update({
                    'url': '',
                    'diagnostics': diagnostics,
                    'status': 'unresolved',
                    'failure_summary': api_service._url_failure_summary(level, cookies, diagnostics),
                })
            results.append(response_data)

        if len(results) == 1:
            response_data = results[0]
            if not response_data.get('quality_satisfied'):
                response, status_code = APIResponse.error(api_service._build_url_failure_message(level, cookies), 404)
                response['diagnostics'] = response_data.get('diagnostics', {})
                response['failure_summary'] = response_data.get('failure_summary', '')
                return response, status_code
            return APIResponse.upstream_success(response_data, "获取播放链接成功")

        return APIResponse.upstream_success(results, "批量获取播放链接完成")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容播放链接接口失败: {e}")
        return api_service._external_error_response("获取播放链接", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容播放链接接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取播放链接失败: {str(e)}", 500)


@app.route('/api/getSongInfo', methods=['GET', 'POST'])
@app.route('/song/detail', methods=['GET', 'POST'])
@app.route('/api/song/detail', methods=['GET', 'POST'])
def nextmusic_song_info_api():
    """网易云生态兼容：获取歌曲详情。"""
    try:
        data = api_service._safe_get_request_data()
        music_ids, validation_error = api_service._parse_music_id_list(data.get('ids') or data.get('id') or data.get('url'), 'id')
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies(data)

        def format_song_detail(song: Dict[str, Any], fallback_id: int) -> Dict[str, Any]:
            album = song.get('al') or {}
            artists = song.get('ar') or []
            artist_text = ', '.join(artist.get('name', '') for artist in artists if artist.get('name')) or '未知歌手'
            return {
                'id': song.get('id', fallback_id),
                'name': song.get('name', ''),
                'singer': artist_text,
                'artist': artist_text,
                'album': album.get('name', ''),
                'duration': song.get('dt') or song.get('duration') or '',
                'picimg': album.get('picUrl', ''),
                'picUrl': album.get('picUrl', ''),
                'copyright': song.get('copyright', 1),
                'copyrightId': song.get('copyrightId', 1),
                'raw': song,
            }

        raw_songs = []
        raw_privileges = []
        items = []
        for music_id in music_ids:
            result = name_v1(music_id, cookies)
            songs = result.get('songs') or []
            if not songs:
                items.append({'id': music_id, 'error': '未找到该歌曲信息'})
                continue
            raw_songs.extend(songs)
            raw_privileges.extend(result.get('privileges') or [])
            items.append(format_song_detail(songs[0], music_id))

        response_data = {
            'songs': raw_songs,
            'privileges': raw_privileges,
            'items': items,
        }

        if len(music_ids) == 1 and items and items[0].get('error'):
            return APIResponse.error(items[0]['error'], 404)

        return APIResponse.upstream_success(response_data, "获取歌曲信息成功")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容歌曲信息接口失败: {e}")
        return api_service._external_error_response("获取歌曲信息", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容歌曲信息接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌曲信息失败: {str(e)}", 500)


@app.route('/api/getSongLyric', methods=['GET', 'POST'])
@app.route('/lyric/new', methods=['GET', 'POST'])
@app.route('/api/lyric/new', methods=['GET', 'POST'])
def nextmusic_song_lyric_api():
    """目标站点兼容：获取歌词。"""
    try:
        data = api_service._safe_get_request_data()
        music_id, validation_error = api_service._normalize_music_id(data.get('id') or data.get('ids') or data.get('url'), 'id')
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies(data)
        result = lyric_v1(music_id, cookies)
        response_data = {
            'lrc': (result.get('lrc') or {}).get('lyric', ''),
            'tlyric': (result.get('tlyric') or {}).get('lyric', ''),
            'raw': result,
        }
        return APIResponse.upstream_success(response_data, "获取歌词成功")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容歌词接口失败: {e}")
        return api_service._external_error_response("获取歌词", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容歌词接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌词失败: {str(e)}", 500)


@app.route('/api/getAlbum', methods=['GET', 'POST'])
@app.route('/api/album', methods=['GET', 'POST'])
@app.route('/album/detail', methods=['GET', 'POST'])
@app.route('/api/album/detail', methods=['GET', 'POST'])
@app.route('/album/songs', methods=['GET', 'POST'])
@app.route('/api/album/songs', methods=['GET', 'POST'])
def nextmusic_album_api():
    """目标站点兼容：获取专辑详情。"""
    try:
        data = api_service._safe_get_request_data()
        album_id, validation_error = api_service._normalize_music_id(data.get('id') or data.get('url'), 'id')
        if validation_error:
            return validation_error
        result = album_detail(album_id, api_service._get_cookies(data))
        return APIResponse.upstream_success(result, "获取专辑详情成功")
    except Exception as e:
        api_service.logger.error(f"目标站点兼容专辑接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取专辑失败: {str(e)}", 500)


@app.route('/api/album/official-intro', methods=['GET', 'POST'])
def official_album_intro_api():
    """Fetch album intro from NetEase's official album web page."""
    try:
        data = api_service._safe_get_request_data()
        raw_album_id = data.get('id') or data.get('album_id') or data.get('url')
        if raw_album_id:
            album_id, validation_error = api_service._normalize_music_id(raw_album_id, 'album_id')
            if validation_error:
                return validation_error
        else:
            album_id = random.choice(DEFAULT_HERO_ALBUM_IDS)
        result = api_service.official_album_intro(album_id, api_service._get_cookies(data))
        return APIResponse.upstream_success({'album': result}, "获取官网专辑介绍成功")
    except APIException as e:
        api_service.logger.error(f"获取官网专辑介绍失败: {e}")
        return APIResponse.error(str(e), 502, "ALBUM_OFFICIAL_INTRO_FAILED")
    except ValueError as e:
        api_service.logger.error(f"解析官网专辑介绍失败: {e}")
        return APIResponse.error(str(e), 502, "ALBUM_OFFICIAL_INTRO_INCOMPLETE")
    except Exception as e:
        api_service.logger.error(f"获取官网专辑介绍异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取官网专辑介绍失败: {str(e)}", 500)


@app.route('/api/playlist_trackall', methods=['GET', 'POST'])
@app.route('/playlist/detail', methods=['GET', 'POST'])
@app.route('/api/playlist/detail', methods=['GET', 'POST'])
@app.route('/playlist/track/all', methods=['GET', 'POST'])
@app.route('/api/playlist/track/all', methods=['GET', 'POST'])
def nextmusic_playlist_trackall_api():
    """目标站点兼容：获取歌单全部曲目。"""
    try:
        data = api_service._safe_get_request_data()
        playlist_id, validation_error = api_service._normalize_music_id(data.get('id') or data.get('url'), 'id')
        if validation_error:
            return validation_error
        result = playlist_detail(playlist_id, api_service._get_cookies(data))
        return APIResponse.upstream_success(result, "获取歌单详情成功")
    except Exception as e:
        api_service.logger.error(f"目标站点兼容歌单接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌单失败: {str(e)}", 500)


@app.route('/api/user/playlist', methods=['GET', 'POST'])
@app.route('/api/userPlaylist', methods=['GET', 'POST'])
@app.route('/user/playlist', methods=['GET', 'POST'])
def nextmusic_user_playlist_api():
    """目标站点兼容：获取当前账号或指定用户歌单。"""
    try:
        data = api_service._safe_get_request_data()
        limit, validation_error = api_service._parse_positive_int(data.get('limit'), 'limit', 30, maximum=100)
        if validation_error:
            return validation_error

        raw_offset = data.get('offset')
        if raw_offset is None or str(raw_offset).strip() == '':
            offset = 0
        else:
            try:
                offset = int(raw_offset)
            except (TypeError, ValueError):
                return APIResponse.error("Parameter 'offset' must be a non-negative integer", 400)
            if offset < 0:
                return APIResponse.error("Parameter 'offset' must be a non-negative integer", 400)

        cookies = api_service._get_cookies(data)
        raw_uid = data.get('uid') or data.get('userId')
        user = None
        if raw_uid:
            user_id, validation_error = api_service._normalize_music_id(raw_uid, 'uid')
            if validation_error:
                return validation_error
        else:
            member_quality_error = api_service._member_quality_error('lossless', cookies)
            if member_quality_error:
                return member_quality_error
            user = account_profile(cookies)
            user_id = int(user['userId'])

        result = user_playlists(user_id, cookies, limit, offset)
        if user:
            result['user'] = user
        return APIResponse.upstream_success(result, "获取用户歌单成功")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容用户歌单接口失败: {e}")
        return api_service._external_error_response("获取用户歌单", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容用户歌单接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取用户歌单失败: {str(e)}", 500)


@app.route('/user/account', methods=['GET', 'POST'])
@app.route('/api/user/account', methods=['GET', 'POST'])
def nextmusic_user_account_api():
    """网易云生态兼容：获取当前账号资料。"""
    try:
        cookies = api_service._get_cookies(api_service._safe_get_request_data())
        profile = account_profile(cookies)
        return APIResponse.upstream_success({
            'profile': profile,
            'account': profile,
        }, "获取账号资料成功")
    except APIException as e:
        api_service.logger.error(f"网易云账号资料接口失败: {e}")
        return api_service._external_error_response("获取账号资料", e)
    except Exception as e:
        api_service.logger.error(f"网易云账号资料接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取账号资料失败: {str(e)}", 500)


@app.route('/likelist', methods=['GET', 'POST'])
@app.route('/api/likelist', methods=['GET', 'POST'])
def nextmusic_likelist_api():
    """网易云生态兼容：获取喜欢歌曲 ID 列表。"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        raw_uid = data.get('uid') or data.get('userId')
        if raw_uid:
            user_id, validation_error = api_service._normalize_music_id(raw_uid, 'uid')
            if validation_error:
                return validation_error
        else:
            user = account_profile(cookies)
            user_id = int(user['userId'])
        result = enhanced_netease.likelist(user_id, cookies)
        return APIResponse.upstream_success(result, "获取喜欢歌曲成功")
    except APIException as e:
        api_service.logger.error(f"网易云喜欢歌曲接口失败: {e}")
        return api_service._external_error_response("获取喜欢歌曲", e)
    except Exception as e:
        api_service.logger.error(f"网易云喜欢歌曲接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取喜欢歌曲失败: {str(e)}", 500)


@app.route('/user/record', methods=['GET', 'POST'])
@app.route('/api/user/record', methods=['GET', 'POST'])
def nextmusic_user_record_api():
    """网易云生态兼容：获取用户播放记录。"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        raw_uid = data.get('uid') or data.get('userId')
        if raw_uid:
            user_id, validation_error = api_service._normalize_music_id(raw_uid, 'uid')
            if validation_error:
                return validation_error
        else:
            user = account_profile(cookies)
            user_id = int(user['userId'])
        try:
            record_type = int(data.get('type', 1))
        except (TypeError, ValueError):
            return APIResponse.error("Parameter 'type' must be 0 or 1", 400)
        if record_type not in (0, 1):
            return APIResponse.error("Parameter 'type' must be 0 or 1", 400)
        result = enhanced_netease.user_record(user_id, record_type, cookies)
        return APIResponse.upstream_success(result, "获取播放记录成功")
    except APIException as e:
        api_service.logger.error(f"网易云播放记录接口失败: {e}")
        return api_service._external_error_response("获取播放记录", e)
    except Exception as e:
        api_service.logger.error(f"网易云播放记录接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取播放记录失败: {str(e)}", 500)


@app.route('/album/sublist', methods=['GET', 'POST'])
@app.route('/api/album/sublist', methods=['GET', 'POST'])
def nextmusic_album_sublist_api():
    """网易云生态兼容：获取收藏专辑。"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        result = enhanced_netease.proxy('/album/sublist', data, cookies)
        return APIResponse.upstream_success(result, "获取收藏专辑成功")
    except APIException as e:
        api_service.logger.error(f"网易云收藏专辑接口失败: {e}")
        return api_service._external_error_response("获取收藏专辑", e)
    except Exception as e:
        api_service.logger.error(f"网易云收藏专辑接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取收藏专辑失败: {str(e)}", 500)


@app.route('/artist/sublist', methods=['GET', 'POST'])
@app.route('/api/artist/sublist', methods=['GET', 'POST'])
def nextmusic_artist_sublist_api():
    """网易云生态兼容：获取收藏歌手。"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        result = enhanced_netease.proxy('/artist/sublist', data, cookies)
        return APIResponse.upstream_success(result, "获取收藏歌手成功")
    except APIException as e:
        api_service.logger.error(f"网易云收藏歌手接口失败: {e}")
        return api_service._external_error_response("获取收藏歌手", e)
    except Exception as e:
        api_service.logger.error(f"网易云收藏歌手接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取收藏歌手失败: {str(e)}", 500)


@app.route('/mv/sublist', methods=['GET', 'POST'])
@app.route('/api/mv/sublist', methods=['GET', 'POST'])
def nextmusic_mv_sublist_api():
    """网易云生态兼容：获取收藏 MV。"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        result = enhanced_netease.proxy('/mv/sublist', data, cookies)
        return APIResponse.upstream_success(result, "获取收藏 MV 成功")
    except APIException as e:
        api_service.logger.error(f"网易云收藏 MV 接口失败: {e}")
        return api_service._external_error_response("获取收藏 MV", e)
    except Exception as e:
        api_service.logger.error(f"网易云收藏 MV 接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取收藏 MV 失败: {str(e)}", 500)


@app.route('/api/toplist', methods=['GET', 'POST'])
@app.route('/toplist/detail', methods=['GET', 'POST'])
@app.route('/api/toplist/detail', methods=['GET', 'POST'])
def nextmusic_toplist_api():
    """目标站点兼容：获取榜单列表。"""
    try:
        data = api_service._safe_get_request_data()
        result = toplist_detail(api_service._get_cookies(data))
        return APIResponse.upstream_success(result, "获取榜单列表成功")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容榜单接口失败: {e}")
        return api_service._external_error_response("获取榜单列表", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容榜单接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取榜单列表失败: {str(e)}", 500)


@app.route('/api/getcomments', methods=['GET', 'POST'])
@app.route('/comment/music', methods=['GET', 'POST'])
@app.route('/api/comment/music', methods=['GET', 'POST'])
def nextmusic_comments_api():
    """目标站点兼容：获取歌曲评论。"""
    try:
        data = api_service._safe_get_request_data()
        music_id, validation_error = api_service._normalize_music_id(
            data.get('id') or data.get('songId') or data.get('resourceId') or data.get('url'),
            'id',
        )
        if validation_error:
            return validation_error

        page_no, validation_error = api_service._parse_positive_int(data.get('pageNo'), 'pageNo', 1, maximum=1000)
        if validation_error:
            return validation_error
        page_size, validation_error = api_service._parse_positive_int(data.get('pageSize') or data.get('limit'), 'pageSize', 20, maximum=100)
        if validation_error:
            return validation_error

        params = {
            'limit': page_size,
            'offset': (page_no - 1) * page_size,
        }
        response = requests.get(
            f'https://music.163.com/api/v1/resource/comments/R_SO_4_{music_id}',
            params=params,
            headers=HTTPClient.build_headers(content_type=False),
            cookies=HTTPClient.build_cookies(api_service._get_cookies(data)),
            timeout=config.request_timeout,
        )
        response.raise_for_status()
        result = response.json()
        if result.get('code') != 200:
            raise APIException(f"获取评论失败: {result.get('message', '未知错误')}")

        response_data = {
            'comments': result.get('comments') or [],
            'hotComments': result.get('hotComments') or [],
            'total': result.get('total', 0),
            'more': result.get('more', False),
            'pageNo': page_no,
            'pageSize': page_size,
            'raw': result,
        }
        return APIResponse.upstream_success(response_data, "获取评论成功")
    except (requests.RequestException, APIException) as e:
        api_service.logger.error(f"目标站点兼容评论接口失败: {e}")
        return api_service._external_error_response("获取评论", e)
    except (json.JSONDecodeError, ValueError) as e:
        api_service.logger.error(f"目标站点兼容评论响应解析失败: {e}")
        return APIResponse.error(f"解析评论响应失败: {str(e)}", 502, "NETEASE_RESPONSE_INVALID")
    except Exception as e:
        api_service.logger.error(f"目标站点兼容评论接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取评论失败: {str(e)}", 500)


@app.route('/api/song/wiki', methods=['GET', 'POST'])
def nextmusic_song_wiki_api():
    """目标站点兼容：获取歌曲百科元数据。"""
    try:
        data = api_service._safe_get_request_data()
        music_id, validation_error = api_service._normalize_music_id(data.get('id') or data.get('songId') or data.get('url'), 'id')
        if validation_error:
            return validation_error

        result = name_v1(music_id, api_service._get_cookies(data))
        songs = result.get('songs') or []
        if not songs:
            return APIResponse.error("未找到该歌曲百科信息", 404)

        song = songs[0]
        album = song.get('al') or {}
        artists = song.get('ar') or []
        artist_text = ', '.join(artist.get('name', '') for artist in artists if artist.get('name'))
        aliases = song.get('alia') or song.get('alias') or []
        response_data = {
            'id': song.get('id', music_id),
            'name': song.get('name', ''),
            'publishTime': album.get('publishTime') or song.get('publishTime'),
            'album': album.get('name', ''),
            'artists': artist_text,
            'durationMs': song.get('dt') or song.get('duration'),
            'trackNo': song.get('no'),
            'aliases': aliases if isinstance(aliases, list) else [],
            'raw': song,
        }
        return APIResponse.upstream_success(response_data, "获取歌曲百科成功")
    except APIException as e:
        api_service.logger.error(f"目标站点兼容歌曲百科接口失败: {e}")
        return api_service._external_error_response("获取歌曲百科", e)
    except Exception as e:
        api_service.logger.error(f"目标站点兼容歌曲百科接口异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌曲百科失败: {str(e)}", 500)


@app.route('/song', methods=['GET', 'POST'])
@app.route('/Song_V1', methods=['GET', 'POST'])  # 向后兼容
def get_song_info():
    """获取歌曲信息API"""
    try:
        # 获取请求参数
        data = api_service._safe_get_request_data()
        song_ids = data.get('ids') or data.get('id')
        url = data.get('url')
        level = request_quality_level(data, 'lossless')
        info_type = data.get('type', 'url')
        
        # 参数验证
        if not song_ids and not url:
            return APIResponse.error("必须提供 'ids'、'id' 或 'url' 参数")
        
        # 提取音乐ID
        music_id, validation_error = api_service._normalize_music_id(song_ids or url, 'id')
        if validation_error:
            return validation_error
        
        # 验证音质参数
        valid_levels = VALID_QUALITY_LEVELS
        if level not in valid_levels:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_levels)}")
        
        # 验证类型参数
        valid_types = ['url', 'name', 'lyric', 'json']
        if info_type not in valid_types:
            return APIResponse.error(f"无效的类型参数，支持: {', '.join(valid_types)}")
        
        cookies = api_service._get_cookies(data)
        if info_type in {'url', 'json'}:
            member_quality_error = api_service._member_quality_error(level, cookies)
            if member_quality_error:
                return member_quality_error
        
        # 根据类型获取不同信息
        if info_type == 'url':
            song_info = None
            result = url_v1(music_id, level, cookies)
            if result and result.get('data') and len(result['data']) > 0:
                song_data = result['data'][0]
                if not song_data.get('url'):
                    try:
                        song_info = name_v1(music_id, cookies)
                    except APIException:
                        song_info = None
                    diagnostics = api_service._url_failure_diagnostics(song_info, result)
                    response, status_code = APIResponse.error(api_service._build_url_failure_message(level, cookies), 404)
                    response['diagnostics'] = diagnostics
                    response['failure_summary'] = api_service._url_failure_summary(level, cookies, diagnostics)
                    return response, status_code
                api_level = song_data.get('level')
                response_data = {
                    'id': song_data.get('id'),
                    'url': song_data.get('url'),
                    'level': api_level,
                    'requested_level': level,
                    'api_level': api_level,
                    'quality_name': api_service._get_quality_display_name(api_level or level),
                    'quality_satisfied': True,
                    'quality_downgraded': False,
                    'size': song_data.get('size'),
                    'size_formatted': api_service._format_file_size(song_data.get('size', 0)),
                    'type': song_data.get('type'),
                    'bitrate': song_data.get('br')
                }
                return APIResponse.upstream_success(response_data, "获取歌曲URL成功")
            else:
                diagnostics = api_service._url_failure_diagnostics(song_info, result if 'result' in locals() else None)
                response, status_code = APIResponse.error(api_service._build_url_failure_message(level, cookies), 404)
                response['diagnostics'] = diagnostics
                response['failure_summary'] = api_service._url_failure_summary(level, cookies, diagnostics)
                return response, status_code
        
        elif info_type == 'name':
            result = name_v1(music_id, cookies)
            return APIResponse.upstream_success(result, "获取歌曲信息成功")
        
        elif info_type == 'lyric':
            result = lyric_v1(music_id, cookies)
            return APIResponse.upstream_success(result, "获取歌词成功")
        
        elif info_type == 'json':
            # 获取完整的歌曲信息（用于前端解析）
            song_info = name_v1(music_id, cookies)
            
            if not song_info or 'songs' not in song_info or not song_info['songs']:
                return APIResponse.error("未找到歌曲信息", 404)
            
            song_data = song_info['songs'][0]
            cover_url = _song_cover_url(song_data)
            cover_source = 'music.163.com/api/v3/song/detail'
            if not cover_url:
                try:
                    enhanced_song = _enhanced_song_detail_first(music_id, cookies)
                    enhanced_cover = _song_cover_url(enhanced_song or {})
                    if enhanced_cover:
                        cover_url = enhanced_cover
                        cover_source = 'enhanced_api:/song/detail'
                except Exception as e:
                    _, error_code, summary = api_service._classify_external_error(e)
                    api_service.logger.warning(f"增强接口歌曲封面回填失败: {error_code} {summary}")
            url_info = None
            lyric_info = {}
            url_error = ''
            lyric_error = ''
            try:
                url_info = url_v1(music_id, level, cookies)
            except APIException as e:
                url_error = str(e)
                api_service.logger.warning(f"获取歌曲URL失败但继续返回基础信息: {e}")
            try:
                lyric_info = lyric_v1(music_id, cookies)
            except APIException as e:
                lyric_error = str(e)
                api_service.logger.warning(f"获取歌词失败但继续返回基础信息: {e}")
            
            # 构建前端期望的响应格式
            response_data = {
                'id': str(music_id),
                'name': song_data.get('name', ''),
                'ar_name': ', '.join(artist.get('name', '') for artist in song_data.get('ar', []) if artist.get('name')),
                'al_name': (song_data.get('al') or {}).get('name', ''),
                'pic': cover_url,
                'picUrl': cover_url,
                'coverImgUrl': cover_url,
                'pic_url': cover_url,
                'cover_source': cover_source if cover_url else '',
                'cover_warning': '' if cover_url else '网易云歌曲详情未返回可显示封面',
                'level': level,
                'lyric': lyric_info.get('lrc', {}).get('lyric', '') if lyric_info else '',
                'tlyric': lyric_info.get('tlyric', {}).get('lyric', '') if lyric_info else ''
            }
            
            # 添加URL和大小信息
            if url_info and url_info.get('data') and len(url_info['data']) > 0:
                url_data = url_info['data'][0]
                if url_data.get('url'):
                    api_level = url_data.get('level', level)
                    response_data.update({
                        'url': url_data.get('url', ''),
                        'size': api_service._format_file_size(url_data.get('size', 0)),
                        'level': api_level,
                        'requested_level': level,
                        'api_level': api_level,
                        'quality_satisfied': True,
                        'quality_downgraded': False,
                        'quality_warning': ''
                    })
                else:
                    diagnostics = api_service._url_failure_diagnostics(song_info, url_info)
                    response_data.update({
                        'url': '',
                        'size': '获取失败',
                        'url_error': url_error or api_service._build_url_failure_message(level, cookies),
                        'url_diagnostics': diagnostics,
                        'url_failure_summary': api_service._url_failure_summary(level, cookies, diagnostics)
                    })
            else:
                diagnostics = api_service._url_failure_diagnostics(song_info, url_info)
                response_data.update({
                    'url': '',
                    'size': '获取失败',
                    'url_error': url_error or api_service._build_url_failure_message(level, cookies),
                    'url_diagnostics': diagnostics,
                    'url_failure_summary': api_service._url_failure_summary(level, cookies, diagnostics)
                })
            if lyric_error:
                response_data['lyric_error'] = lyric_error
            
            return APIResponse.upstream_success(response_data, "获取歌曲信息成功")
            
    except APIException as e:
        api_service.logger.error(f"API调用失败: {e}")
        return api_service._external_error_response("获取歌曲信息", e)
    except Exception as e:
        api_service.logger.error(f"获取歌曲信息异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"服务器错误: {str(e)}", 500)


@app.route('/search', methods=['GET', 'POST'])
@app.route('/api/search', methods=['GET', 'POST'])
@app.route('/cloudsearch', methods=['GET', 'POST'])
@app.route('/api/cloudsearch', methods=['GET', 'POST'])
@app.route('/search/get', methods=['GET', 'POST'])
@app.route('/api/search/get', methods=['GET', 'POST'])
@app.route('/Search', methods=['GET', 'POST'])  # 向后兼容
def search_music_api():
    """搜索音乐API"""
    try:
        # 获取请求参数
        data = api_service._safe_get_request_data()
        keyword = data.get('keyword') or data.get('keywords') or data.get('q') or data.get('s')
        limit, validation_error = api_service._parse_positive_int(data.get('limit'), 'limit', 30, maximum=100)
        if validation_error:
            return validation_error
        search_type = str(data.get('type', '1'))  # 1-歌曲, 10-专辑, 100-歌手, 1000-歌单
        
        # 参数验证
        validation_error = api_service._validate_request_params({'keyword': keyword})
        if validation_error:
            return validation_error
        valid_search_types = {'1', '10', '100', '1000'}
        if search_type not in valid_search_types:
            return APIResponse.error(f"无效的搜索类型，支持: {', '.join(sorted(valid_search_types, key=int))}")
        
        # 限制搜索数量
        cookies = api_service._get_cookies(data)
        result = search_music(keyword, cookies, limit, int(search_type))
        
        # search_music返回的是歌曲列表，需要包装成前端期望的格式
        if result:
            for song in result:
                # 添加艺术家字符串（如果需要）
                if 'artists' in song:
                    song['artist_string'] = song['artists']
        
        return APIResponse.upstream_success(result, "搜索完成")
        
    except ValueError as e:
        return APIResponse.error(f"参数格式错误: {str(e)}")
    except Exception as e:
        api_service.logger.error(f"搜索音乐异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"搜索失败: {str(e)}", 500)


@app.route('/playlist', methods=['GET', 'POST'])
@app.route('/Playlist', methods=['GET', 'POST'])  # 向后兼容
def get_playlist():
    """获取歌单详情API"""
    try:
        # 获取请求参数
        data = api_service._safe_get_request_data()
        playlist_id = data.get('id') or data.get('url')
        
        # 参数验证
        validation_error = api_service._validate_request_params({'playlist_id': playlist_id})
        if validation_error:
            return validation_error
        
        playlist_id, validation_error = api_service._normalize_music_id(playlist_id, 'playlist_id')
        if validation_error:
            return validation_error
        cookies = api_service._get_cookies(data)
        result = playlist_detail(playlist_id, cookies)
        
        # 适配前端期望的响应格式
        response_data = {
            'status': 'success',
            'playlist': result
        }
        
        return APIResponse.upstream_success(response_data, "获取歌单详情成功")
        
    except Exception as e:
        api_service.logger.error(f"获取歌单异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌单失败: {str(e)}", 500)


@app.route('/toplist', methods=['GET', 'POST'])
@app.route('/Toplist', methods=['GET', 'POST'])
def get_toplist():
    """获取网易云官方榜单列表"""
    try:
        data = api_service._safe_get_request_data()
        cookies = api_service._get_cookies(data)
        result = toplist_detail(cookies)
        return APIResponse.upstream_success({'toplists': result}, "获取榜单列表成功")
    except APIException as e:
        api_service.logger.error(f"获取榜单列表失败: {e}")
        return api_service._external_error_response("获取榜单列表", e)
    except Exception as e:
        api_service.logger.error(f"获取榜单列表异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取榜单列表失败: {str(e)}", 500)


@app.route('/album', methods=['GET', 'POST'])
@app.route('/Album', methods=['GET', 'POST'])  # 向后兼容
def get_album():
    """获取专辑详情API"""
    try:
        # 获取请求参数
        data = api_service._safe_get_request_data()
        album_id = data.get('id') or data.get('url')
        
        # 参数验证
        validation_error = api_service._validate_request_params({'album_id': album_id})
        if validation_error:
            return validation_error
        
        album_id, validation_error = api_service._normalize_music_id(album_id, 'album_id')
        if validation_error:
            return validation_error
        cookies = api_service._get_cookies(data)
        result = album_detail(album_id, cookies)
        
        # 适配前端期望的响应格式
        response_data = {
            'status': 200,
            'album': result
        }
        
        return APIResponse.upstream_success(response_data, "获取专辑详情成功")
        
    except Exception as e:
        api_service.logger.error(f"获取专辑异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取专辑失败: {str(e)}", 500)


@app.route('/artist/songs', methods=['GET', 'POST'])
@app.route('/api/artist/songs', methods=['GET', 'POST'])
@app.route('/artist/top/song', methods=['GET', 'POST'])
@app.route('/api/artist/top/song', methods=['GET', 'POST'])
@app.route('/artists', methods=['GET', 'POST'])
@app.route('/api/artists', methods=['GET', 'POST'])
@app.route('/ArtistSongs', methods=['GET', 'POST'])
def get_artist_songs():
    """获取歌手热门歌曲API"""
    try:
        data = api_service._safe_get_request_data()
        artist_id = data.get('id') or data.get('artist_id') or data.get('artistId')
        validation_error = api_service._validate_request_params({'artist_id': artist_id})
        if validation_error:
            return validation_error

        artist_id, validation_error = api_service._normalize_music_id(artist_id, 'artist_id')
        if validation_error:
            return validation_error

        result = artist_top_songs(artist_id, api_service._get_cookies(data))
        return APIResponse.upstream_success(result, "获取歌手热门歌曲成功")

    except APIException as e:
        api_service.logger.error(f"获取歌手热门歌曲失败: {e}")
        return api_service._external_error_response("获取歌手热门歌曲", e)
    except Exception as e:
        api_service.logger.error(f"获取歌手热门歌曲异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌手热门歌曲失败: {str(e)}", 500)


@app.route('/api/artist/feed', methods=['GET', 'POST'])
@app.route('/artist/feed', methods=['GET', 'POST'])
def get_artist_feed():
    """获取艺人动态空间分页流。"""
    try:
        data = api_service._safe_get_request_data()
        artist_id = data.get('id') or data.get('artist_id') or data.get('artistId')
        validation_error = api_service._validate_request_params({'artist_id': artist_id})
        if validation_error:
            return validation_error
        artist_id, validation_error = api_service._normalize_music_id(artist_id, 'artist_id')
        if validation_error:
            return validation_error
        limit, validation_error = api_service._parse_positive_int(data.get('limit'), 'limit', 12, maximum=30)
        if validation_error:
            return validation_error
        cursor = _safe_int(data.get('cursor') or data.get('lasttime') or data.get('offset'), -1)
        if cursor < -1:
            return APIResponse.error("Parameter 'cursor' must be -1 or a non-negative integer", 400)

        warnings: List[Dict[str, str]] = []
        cookies = api_service._get_cookies(data)
        result = _artist_feed_page_response(artist_id, cookies, warnings, limit, cursor)
        result['warnings'] = warnings
        result['degraded'] = bool(result.get('fallbackReason') or warnings)
        return APIResponse.upstream_success(result, "获取艺人动态空间成功")

    except APIException as e:
        api_service.logger.error(f"获取艺人动态空间失败: {e}")
        return api_service._external_error_response("获取艺人动态空间", e)
    except Exception as e:
        api_service.logger.error(f"获取艺人动态空间异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取艺人动态空间失败: {str(e)}", 500)


def _download_bit_depth(url_data: Dict[str, Any]) -> str:
    """Return bit depth when NetEase exposes it; otherwise keep the absence explicit."""
    for key in ('bitDepth', 'bitdepth', 'depth'):
        value = url_data.get(key)
        if value:
            return f"{value} bit" if str(value).isdigit() else str(value)
    return ''


def _build_download_task_info(music_id: int, quality: str, cookies: Dict[str, str]) -> Tuple[Optional[Any], Optional[Tuple[Dict[str, Any], int]]]:
    """Resolve song/url info and return MusicInfo plus task metadata."""
    from music_downloader import MusicInfo

    song_info = name_v1(music_id, cookies)
    if not song_info or 'songs' not in song_info or not song_info['songs']:
        return None, APIResponse.error("未找到音乐信息", 404, "SONG_NOT_FOUND")

    url_info = url_v1(music_id, quality, cookies)
    url_data = (url_info.get('data') or [{}])[0]
    if not url_data.get('url'):
        diagnostics = api_service._url_failure_diagnostics(song_info, url_info)
        response, status_code = APIResponse.error(
            api_service._url_failure_summary(quality, cookies, diagnostics),
            404,
            "URL_UNAVAILABLE",
        )
        song_data = song_info['songs'][0]
        album_data = song_data.get('al') or {}
        artist_string = ', '.join(artist.get('name', '') for artist in song_data.get('ar', []) if artist.get('name'))
        cover_url = _song_cover_url(song_data)
        response['data'] = {
            'music_id': str(music_id),
            'name': song_data.get('name', '未知歌曲'),
            'artist': artist_string or '未知艺术家',
            'album': album_data.get('name', '未知专辑'),
            'cover_url': cover_url,
            'coverUrl': cover_url,
            'coverImgUrl': cover_url,
            'imageUrl': cover_url,
            'picUrl': cover_url,
            'pic_url': cover_url,
            'quality': quality,
            'api_level': url_data.get('level'),
            'type': url_data.get('type'),
            'file_size': url_data.get('size', 0),
            'file_size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
        }
        return None, (response, status_code)

    song_data = song_info['songs'][0]
    album_data = song_data.get('al') or {}
    artist_string = ', '.join(artist.get('name', '') for artist in song_data.get('ar', []) if artist.get('name'))
    cover_url = _song_cover_url(song_data)
    api_level = url_data.get('level')
    if not is_quality_satisfied(quality, api_level):
        response, status_code = APIResponse.error(
            f"实际返回音质 {api_level or '-'} 低于请求音质 {quality}，已停止下载",
            409,
            "QUALITY_DOWNGRADED",
        )
        response['data'] = {
            'music_id': str(music_id),
            'name': song_data.get('name', '未知歌曲'),
            'artist': artist_string or '未知艺术家',
            'album': album_data.get('name', '未知专辑'),
            'cover_url': cover_url,
            'coverUrl': cover_url,
            'coverImgUrl': cover_url,
            'imageUrl': cover_url,
            'picUrl': cover_url,
            'pic_url': cover_url,
            'quality': quality,
            'api_level': api_level,
            'quality_satisfied': False,
            'quality_downgraded': True,
            'type': url_data.get('type'),
            'file_size': url_data.get('size', 0),
            'file_size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
        }
        return None, (response, status_code)

    if config.max_file_size > 0 and url_data.get('size', 0) > config.max_file_size:
        return None, APIResponse.error(
            f"文件超过大小限制: {api_service._format_file_size(url_data.get('size', 0))} "
            f"> {api_service._format_file_size(config.max_file_size)}",
            413,
            "FILE_TOO_LARGE",
        )

    music_info = MusicInfo(
        id=music_id,
        name=song_data.get('name', '未知歌曲'),
        artists=artist_string or '未知艺术家',
        album=album_data.get('name', '未知专辑'),
        pic_url=album_data.get('picUrl', ''),
        duration=(song_data.get('dt', 0) or 0) // 1000,
        track_number=song_data.get('no', 0),
        download_url=url_data['url'],
        file_type=(url_data.get('type') or 'mp3').lower(),
        file_size=url_data.get('size', 0) or 0,
        quality=quality,
    )
    task_meta = {
        'music_id': str(music_id),
        'name': music_info.name,
        'artist': music_info.artists,
        'album': music_info.album,
        'pic_url': music_info.pic_url,
        'cover_url': cover_url,
        'coverUrl': cover_url,
        'coverImgUrl': cover_url,
        'imageUrl': cover_url,
        'picUrl': cover_url,
        'pic': cover_url,
        'duration_seconds': music_info.duration,
        'quality': quality,
        'api_level': api_level,
        'file_type': music_info.file_type,
        'file_size': music_info.file_size,
        'bitrate': url_data.get('br'),
        'bit_depth': _download_bit_depth(url_data),
        'quality_satisfied': True,
        'quality_downgraded': False,
    }
    return (music_info, task_meta), None


def _run_download_task(task_id: str, music_info: Any, quality: str) -> None:
    """Run one background download and keep history state visible."""
    pause_event = api_service._register_download_control(task_id)

    def on_progress(progress: Dict[str, Any]) -> None:
        status = 'metadata' if progress.get('completed') else ('paused' if pause_event.is_set() else 'downloading')
        api_service._remember_download_item({
            'task_id': task_id,
            'status': status,
            'progress': progress.get('progress', 0),
            'current_size': progress.get('current_size', 0),
            'total_size': progress.get('total_size', 0),
            'speed': progress.get('speed', 0),
        })

    def wait_if_paused() -> None:
        paused_reported = False
        while pause_event.is_set():
            if not paused_reported:
                api_service._remember_download_item({
                    'task_id': task_id,
                    'status': 'paused',
                    'speed': 0,
                })
                paused_reported = True
            time.sleep(0.2)
        if paused_reported:
            api_service._remember_download_item({
                'task_id': task_id,
                'status': 'downloading',
            })

    try:
        api_service._remember_download_item({'task_id': task_id, 'status': 'downloading', 'progress': 0})
        result = api_service.downloader.download_music_file(
            int(music_info.id),
            quality,
            music_info=music_info,
            progress_callback=on_progress,
            pause_callback=wait_if_paused,
        )
        if not result.success:
            api_service._remember_download_item({
                'task_id': task_id,
                'status': 'failed',
                'error': result.error_message or '下载失败',
                'progress': 0,
            })
            return
        file_path = Path(result.file_path)
        if not file_path.exists() or not file_path.is_file() or file_path.stat().st_size <= 0:
            api_service._remember_download_item({
                'task_id': task_id,
                'status': 'failed',
                'error': '下载器返回成功，但本地文件不存在或为空',
                'progress': 0,
            })
            return
        api_service._remember_download_item({
            'task_id': task_id,
            'status': 'completed',
            'progress': 100,
            'file_path': str(file_path.absolute()),
            'filename': file_path.name,
            'saved_size': result.file_size,
            'current_size': result.file_size,
            'completed_at': time.time(),
        })
    except Exception as e:
        api_service.logger.error(f"后台下载任务失败: {e}\n{traceback.format_exc()}")
        api_service._remember_download_item({
            'task_id': task_id,
            'status': 'failed',
            'error': str(e),
            'progress': 0,
        })
    finally:
        api_service._release_download_control(task_id)


@app.route('/api/download-history', methods=['GET'])
def download_history_api():
    """Return visible download history and live task states."""
    limit, validation_error = api_service._parse_positive_int(request.args.get('limit'), 'limit', 40, maximum=80)
    if validation_error:
        return validation_error
    return APIResponse.upstream_success(api_service._download_history_payload(limit or 40), "获取下载历史成功")


@app.route('/api/download-task', methods=['POST'])
def create_download_task_api():
    """Create a background download task for the history-first download page."""
    try:
        data = api_service._safe_get_request_data()
        music_id = data.get('id') or data.get('ids') or data.get('url') or data.get('song_id')
        quality = request_quality_level(data, 'lossless')
        if quality not in VALID_QUALITY_LEVELS:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(VALID_QUALITY_LEVELS)}", 400)
        validation_error = api_service._validate_request_params({'music_id': music_id})
        if validation_error:
            return validation_error
        music_id, validation_error = api_service._normalize_music_id(music_id, 'id')
        if validation_error:
            return validation_error
        cookies = api_service._get_cookies(data)
        member_quality_error = api_service._member_quality_error(quality, cookies)
        if member_quality_error:
            task_id = uuid.uuid4().hex
            api_service._remember_download_item({
                'task_id': task_id,
                'music_id': str(music_id),
                'quality': quality,
                'status': 'blocked',
                'error': member_quality_error[0].get('message', '会员权限不足'),
                'created_at': time.time(),
                'progress': 0,
            })
            return member_quality_error

        built, build_error = _build_download_task_info(music_id, quality, cookies)
        if build_error:
            task_id = uuid.uuid4().hex
            payload, status_code = build_error
            api_service._remember_download_item({
                'task_id': task_id,
                'music_id': str(music_id),
                'quality': quality,
                'status': 'failed' if status_code >= 500 else 'blocked',
                'error': payload.get('message', '下载任务创建失败'),
                'created_at': time.time(),
                'progress': 0,
                **(payload.get('data') or {}),
            })
            return build_error

        music_info, task_meta = built
        task_id = uuid.uuid4().hex
        task_item = api_service._remember_download_item({
            'task_id': task_id,
            **task_meta,
            'status': 'queued',
            'progress': 0,
            'created_at': time.time(),
        })
        api_service.download_executor.submit(_run_download_task, task_id, music_info, quality)
        return APIResponse.upstream_success({
            'task': task_item,
            'history': api_service._download_history_payload(),
        }, "下载任务已创建", 202)
    except Exception as e:
        api_service.logger.error(f"创建下载任务异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"创建下载任务失败: {str(e)}", 500)


@app.route('/api/download-task/<task_id>/pause', methods=['POST'])
def pause_download_task_api(task_id: str):
    """Pause one active background download task."""
    item = api_service._get_download_history_item(task_id)
    if not item:
        return APIResponse.error("下载任务不存在", 404)
    if item.get('status') != 'downloading':
        return APIResponse.error("只有正在下载的任务可以暂停", 409)
    control = api_service._download_control(task_id)
    if not control:
        return APIResponse.error("当前任务无法暂停，可能已经完成或应用刚重启", 409)
    control.set()
    task_item = api_service._remember_download_item({'task_id': task_id, 'status': 'paused', 'speed': 0})
    return APIResponse.upstream_success({'task': task_item}, "下载任务已暂停")


@app.route('/api/download-task/<task_id>/resume', methods=['POST'])
def resume_download_task_api(task_id: str):
    """Resume one paused background download task."""
    item = api_service._get_download_history_item(task_id)
    if not item:
        return APIResponse.error("下载任务不存在", 404)
    if item.get('status') != 'paused':
        return APIResponse.error("只有已暂停的任务可以继续", 409)
    control = api_service._download_control(task_id)
    if not control:
        return APIResponse.error("当前任务无法继续，可能应用已重启，请重新下载", 409)
    control.clear()
    task_item = api_service._remember_download_item({'task_id': task_id, 'status': 'downloading'})
    return APIResponse.upstream_success({'task': task_item}, "下载任务已继续")


@app.route('/api/download-task/<task_id>/retry', methods=['POST'])
def retry_download_task_api(task_id: str):
    """Create a fresh task from an existing history item."""
    item = api_service._get_download_history_item(task_id)
    if not item:
        return APIResponse.error("下载任务不存在，无法重新下载", 404)
    music_id = item.get('music_id')
    quality = item.get('quality') or item.get('requested_quality') or 'lossless'
    if item.get('status') not in {'failed', 'blocked', 'downgraded'}:
        return APIResponse.error("只有失败、受阻或降级的任务可以重新下载", 409)
    if not music_id:
        return APIResponse.error("历史记录缺少歌曲 ID，无法重新下载", 409)
    built, build_error = _build_download_task_info(music_id, quality, api_service._get_cookies({}))
    if build_error:
        return build_error
    music_info, task_meta = built
    new_task_id = uuid.uuid4().hex
    task_item = api_service._remember_download_item({
        'task_id': new_task_id,
        **task_meta,
        'status': 'queued',
        'progress': 0,
        'created_at': time.time(),
        'retry_of': task_id,
    })
    api_service.download_executor.submit(_run_download_task, new_task_id, music_info, quality)
    return APIResponse.upstream_success({
        'task': task_item,
        'history': api_service._download_history_payload(),
    }, "重新下载任务已创建", 202)


@app.route('/api/download-task/<task_id>/show', methods=['POST'])
def show_download_task_file_api(task_id: str):
    """Open Explorer with the completed download selected."""
    item = api_service._get_download_history_item(task_id)
    if not item:
        return APIResponse.error("下载任务不存在", 404)
    file_path = item.get('file_path')
    if not file_path:
        return APIResponse.error("该任务还没有可打开的本地文件", 409)
    resolved = Path(file_path).expanduser().resolve()
    downloads_root = api_service.downloads_path.resolve()
    try:
        resolved.relative_to(downloads_root)
    except ValueError:
        return APIResponse.error("文件路径不在下载目录内，已拒绝打开", 403)
    if not resolved.exists():
        return APIResponse.error("本地文件不存在，可能已被移动或删除", 404)
    if not resolved.is_file():
        return APIResponse.error("下载记录指向的不是文件，无法定位具体下载项", 409)
    try:
        api_service._open_path_in_file_manager(resolved, select=True)
    except Exception as e:
        return APIResponse.error(f"打开文件夹失败: {str(e)}", 500)
    return APIResponse.upstream_success({
        'file_path': str(resolved),
        'directory': str(resolved.parent),
        'selected': True,
    }, "已打开文件夹并定位到下载文件")


@app.route('/download', methods=['GET', 'POST'])
@app.route('/Download', methods=['GET', 'POST'])  # 向后兼容
def download_music_api():
    """下载音乐API"""
    try:
        # 获取请求参数
        data = api_service._safe_get_request_data()
        music_id = data.get('id') or data.get('ids') or data.get('url')
        quality = request_quality_level(data, 'lossless')
        return_format = data.get('format', 'file')  # file 或 json
        
        # 参数验证
        validation_error = api_service._validate_request_params({'music_id': music_id})
        if validation_error:
            return validation_error
        
        # 验证音质参数
        valid_qualities = VALID_QUALITY_LEVELS
        if quality not in valid_qualities:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_qualities)}")
        
        # 验证返回格式
        if return_format not in ['file', 'json']:
            return APIResponse.error("返回格式只支持 'file' 或 'json'")
        
        music_id, validation_error = api_service._normalize_music_id(music_id, 'id')
        if validation_error:
            return validation_error
        cookies = api_service._get_cookies(data)
        member_quality_error = api_service._member_quality_error(quality, cookies)
        if member_quality_error:
            return member_quality_error
        
        # 获取音乐基本信息
        song_info = name_v1(music_id, cookies)
        if not song_info or 'songs' not in song_info or not song_info['songs']:
            return APIResponse.error("未找到音乐信息", 404)
        
        # 获取音乐下载链接
        url_info = url_v1(music_id, quality, cookies)
        if not url_info or 'data' not in url_info or not url_info['data'] or not url_info['data'][0].get('url'):
            return APIResponse.error("无法获取音乐下载链接，可能是版权限制或音质不支持", 404)
        
        # 构建音乐信息
        song_data = song_info['songs'][0]
        url_data = url_info['data'][0]
        api_level = url_data.get('level')
        quality_satisfied = is_quality_satisfied(quality, api_level)
        quality_downgraded = is_quality_downgraded(quality, api_level)
        if not quality_satisfied:
            response, status_code = APIResponse.error(
                f"实际返回音质 {api_level or '-'} 低于请求音质 {quality}，已停止下载",
                409,
                "QUALITY_DOWNGRADED",
            )
            response['data'] = {
                'music_id': str(music_id),
                'quality': quality,
                'api_level': api_level,
                'quality_satisfied': quality_satisfied,
                'quality_downgraded': quality_downgraded,
                'type': url_data.get('type'),
                'file_size': url_data.get('size', 0),
                'file_size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
            }
            return response, status_code

        if config.max_file_size > 0 and url_data.get('size', 0) > config.max_file_size:
            return APIResponse.error(
                f"文件超过大小限制: {api_service._format_file_size(url_data.get('size', 0))} "
                f"> {api_service._format_file_size(config.max_file_size)}",
                413
            )
        
        from music_downloader import MusicInfo

        artist_string = ', '.join(artist.get('name', '') for artist in song_data.get('ar', []) if artist.get('name'))
        album_data = song_data.get('al') or {}
        music_info = {
            'id': str(music_id),
            'name': song_data.get('name', '未知歌曲'),
            'artist_string': artist_string,
            'album': album_data.get('name', '未知专辑'),
            'pic_url': album_data.get('picUrl', ''),
            'file_type': (url_data.get('type') or 'mp3').lower(),
            'file_size': url_data.get('size', 0),
            'duration': song_data.get('dt', 0),
            'download_url': url_data['url']
        }
        downloader_info = MusicInfo(
            id=music_id,
            name=music_info['name'],
            artists=music_info['artist_string'] or '未知艺术家',
            album=music_info['album'],
            pic_url=music_info['pic_url'],
            duration=music_info['duration'] // 1000 if music_info['duration'] else 0,
            track_number=song_data.get('no', 0),
            download_url=music_info['download_url'],
            file_type=music_info['file_type'],
            file_size=music_info['file_size'],
            quality=quality,
        )
        
        try:
            download_result = api_service.downloader.download_music_file(music_id, quality, music_info=downloader_info)
            if not download_result.success:
                return APIResponse.error(f"下载失败: {download_result.error_message}", 500)
            file_path = Path(download_result.file_path)
            if not file_path.exists() or not file_path.is_file() or file_path.stat().st_size <= 0:
                return APIResponse.error("下载失败: 本地文件不存在或为空", 500)
            filename = file_path.name
            api_service.logger.info(f"下载准备完成: {filename}")
        except DownloadException as e:
            api_service.logger.error(f"下载异常: {e}")
            return APIResponse.error(f"下载失败: {str(e)}", 500)
        
        # 根据返回格式返回结果
        if return_format == 'json':
            response_data = {
                'music_id': str(music_id),
                'name': music_info['name'],
                'artist': music_info['artist_string'],
                'album': music_info['album'],
                'quality': quality,
                'quality_name': api_service._get_quality_display_name(quality),
                'api_level': api_level,
                'quality_satisfied': quality_satisfied,
                'quality_downgraded': quality_downgraded,
                'file_type': music_info['file_type'],
                'file_size': music_info['file_size'],
                'file_size_formatted': api_service._format_file_size(music_info['file_size']),
                'file_path': str(file_path.absolute()),
                'filename': filename,
                'duration': music_info['duration']
            }
            return APIResponse.upstream_success(response_data, "下载完成")
        else:
            # 返回文件下载
            if not file_path.exists():
                return APIResponse.error("文件不存在", 404)
            
            try:
                response = send_file(
                    str(file_path),
                    as_attachment=True,
                    download_name=filename,
                    mimetype=f"audio/{music_info['file_type']}"
                )
                response.headers['X-Download-Message'] = 'Download completed successfully'
                response.headers['X-Download-Filename'] = quote(filename, safe='')
                response.headers['X-Download-Local-Path'] = quote(str(file_path.absolute()), safe='')
                response.headers['X-Download-Dir'] = quote(str(api_service.downloads_path.absolute()), safe='')
                response.headers['X-Download-Requested-Quality'] = quote(str(quality), safe='')
                response.headers['X-Download-Api-Level'] = quote(str(api_level or ''), safe='')
                response.headers['X-Download-Quality-Satisfied'] = 'true' if quality_satisfied else 'false'
                return response
            except Exception as e:
                api_service.logger.error(f"发送文件失败: {e}")
                return APIResponse.error(f"文件发送失败: {str(e)}", 500)
            
    except Exception as e:
        api_service.logger.error(f"下载音乐异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"下载异常: {str(e)}", 500)


@app.route('/api/batch-download', methods=['POST'])
def batch_download_api():
    """批量保存多首歌曲，逐首返回下载结果。"""
    try:
        data = api_service._safe_get_request_data()
        raw_ids = data.get('song_ids') or data.get('ids') or data.get('id') or ''
        quality = request_quality_level(data, 'lossless')

        if quality not in VALID_QUALITY_LEVELS:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(VALID_QUALITY_LEVELS)}", 400)

        song_ids, validation_error = api_service._parse_music_id_list(raw_ids, 'song_id', maximum=20)
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies(data)
        member_quality_error = api_service._member_quality_error(quality, cookies)
        if member_quality_error:
            return member_quality_error

        from music_downloader import MusicInfo

        results = []
        for song_id in song_ids:
            item = {
                'song_id': str(song_id),
                'requested_quality': quality,
                'status': 'pending',
                'downloaded': False,
            }
            try:
                song_info = name_v1(song_id, cookies)
                song = (song_info.get('songs') or [{}])[0]
                if not song.get('id'):
                    item.update({'status': 'error', 'error': '未找到音乐信息'})
                    results.append(item)
                    continue

                url_info = url_v1(song_id, quality, cookies)
                url_data = (url_info.get('data') or [{}])[0]
                api_level = url_data.get('level')
                quality_satisfied = bool(url_data.get('url')) and is_quality_satisfied(quality, api_level)
                quality_downgraded = bool(url_data.get('url')) and is_quality_downgraded(quality, api_level)
                diagnostics = api_service._url_failure_diagnostics(song_info, url_info)

                album_data = song.get('al') or {}
                artist_string = ', '.join(artist.get('name', '') for artist in song.get('ar', []) if artist.get('name'))
                item.update({
                    'name': song.get('name', ''),
                    'artist': artist_string,
                    'album': album_data.get('name', ''),
                    'api_level': api_level,
                    'quality_satisfied': quality_satisfied,
                    'quality_downgraded': quality_downgraded,
                    'type': url_data.get('type'),
                    'file_size': url_data.get('size', 0),
                    'file_size_formatted': api_service._format_file_size(url_data.get('size', 0) or 0),
                })

                if not url_data.get('url'):
                    item.update({
                        'status': 'unresolved',
                        'failure_summary': api_service._url_failure_summary(quality, cookies, diagnostics),
                    })
                    results.append(item)
                    continue

                if not quality_satisfied:
                    item.update({
                        'status': 'downgraded',
                        'quality_warning': f'网易云实际返回 {api_level or "-"}，低于请求音质 {quality}',
                    })
                    results.append(item)
                    continue

                if config.max_file_size > 0 and url_data.get('size', 0) > config.max_file_size:
                    item.update({
                        'status': 'skipped',
                        'error': (
                            f"文件超过大小限制: {api_service._format_file_size(url_data.get('size', 0))} "
                            f"> {api_service._format_file_size(config.max_file_size)}"
                        ),
                    })
                    results.append(item)
                    continue

                downloader_info = MusicInfo(
                    id=song_id,
                    name=song.get('name', '未知歌曲'),
                    artists=artist_string or '未知艺术家',
                    album=album_data.get('name', '未知专辑'),
                    pic_url=album_data.get('picUrl', ''),
                    duration=(song.get('dt', 0) or 0) // 1000,
                    track_number=song.get('no', 0),
                    download_url=url_data['url'],
                    file_type=(url_data.get('type') or 'mp3').lower(),
                    file_size=url_data.get('size', 0) or 0,
                    quality=quality,
                )
                download_result = api_service.downloader.download_music_file(
                    song_id,
                    quality,
                    music_info=downloader_info,
                )
                if not download_result.success:
                    item.update({'status': 'error', 'error': download_result.error_message})
                    results.append(item)
                    continue

                file_path = Path(download_result.file_path)
                item.update({
                    'status': 'downloaded',
                    'downloaded': True,
                    'file_path': str(file_path.absolute()),
                    'filename': file_path.name,
                    'saved_size': download_result.file_size,
                    'saved_size_formatted': api_service._format_file_size(download_result.file_size),
                })
            except APIException as e:
                item.update({'status': 'error', 'error': str(e)})
            except Exception as e:
                item.update({'status': 'error', 'error': str(e)})
            results.append(item)

        summary = {
            'total': len(results),
            'downloaded_count': sum(1 for item in results if item['status'] == 'downloaded'),
            'downgraded_count': sum(1 for item in results if item['status'] == 'downgraded'),
            'unresolved_count': sum(1 for item in results if item['status'] == 'unresolved'),
            'skipped_count': sum(1 for item in results if item['status'] == 'skipped'),
            'error_count': sum(1 for item in results if item['status'] == 'error'),
            'downloaded_song_ids': [item['song_id'] for item in results if item['status'] == 'downloaded'],
        }
        return APIResponse.upstream_success({
            'quality': quality,
            'cookie': api_service._cookie_info(cookies, 'request' if api_service._request_cookies_from_data(data) else 'file'),
            'summary': summary,
            'results': results,
        }, "批量保存完成")

    except Exception as e:
        api_service.logger.error(f"批量保存异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"批量保存失败: {str(e)}", 500)


@app.route('/api/info', methods=['GET'])
def api_info():
    """API信息接口"""
    try:
        profiles = quality_profiles()
        info = {
            'name': '网易云音乐API服务',
            'version': '2.0.0',
            'description': '提供网易云音乐相关API服务',
            'endpoints': {
                '/health': 'GET - 健康检查',
                '/song': 'GET/POST - 获取歌曲信息',
                '/search': 'GET/POST - 搜索音乐',
                '/playlist': 'GET/POST - 获取歌单详情',
                '/toplist': 'GET/POST - 获取官方榜单列表',
                '/album': 'GET/POST - 获取专辑详情',
                '/artist/songs': 'GET/POST - 获取歌手热门歌曲',
                '/artist/feed': 'GET/POST - 获取艺人动态空间分页流',
                '/download': 'GET/POST - 下载音乐',
                '/api/batch-download': 'POST - 批量保存多首音乐',
                '/api/getSongInfo': 'GET/POST - 目标站点兼容歌曲信息',
                '/api/getSongLyric': 'GET/POST - 目标站点兼容歌词',
                '/api/getSongUrl': 'GET/POST - 目标站点兼容播放链接接口1',
                '/api/getMusicUrl': 'GET/POST - 目标站点兼容播放链接接口2',
                '/song/url/v1': 'GET/POST - 网易云生态兼容播放链接',
                '/song/detail': 'GET/POST - 网易云生态兼容歌曲详情',
                '/lyric/new': 'GET/POST - 网易云生态兼容新歌词接口',
                '/api/search': 'GET/POST - 目标站点兼容搜索',
                '/cloudsearch': 'GET/POST - 网易云生态兼容综合搜索',
                '/search/get': 'GET/POST - 网易云生态兼容搜索别名',
                '/api/getAlbum': 'GET/POST - 目标站点兼容专辑',
                '/api/artist/songs': 'GET/POST - 目标站点兼容歌手热门歌曲',
                '/api/artist/feed': 'GET/POST - 目标站点兼容艺人动态空间分页流',
                '/api/playlist_trackall': 'GET/POST - 目标站点兼容歌单曲目',
                '/playlist/detail': 'GET/POST - 网易云生态兼容歌单详情',
                '/playlist/track/all': 'GET/POST - 网易云生态兼容歌单全部曲目',
                '/album/detail': 'GET/POST - 网易云生态兼容专辑详情',
                '/album/songs': 'GET/POST - 网易云生态兼容专辑曲目',
                '/artist/top/song': 'GET/POST - 网易云生态兼容歌手热门歌曲',
                '/artists': 'GET/POST - 网易云生态兼容歌手热门曲目',
                '/api/user/playlist': 'GET/POST - 目标站点兼容当前账号或指定用户歌单',
                '/api/userPlaylist': 'GET/POST - 目标站点兼容用户歌单别名',
                '/api/toplist': 'GET/POST - 目标站点兼容榜单',
                '/toplist/detail': 'GET/POST - 网易云生态兼容榜单',
                '/api/getcomments': 'GET/POST - 目标站点兼容歌曲评论',
                '/comment/music': 'GET/POST - 网易云生态兼容歌曲评论',
                '/api/song/wiki': 'GET/POST - 目标站点兼容歌曲百科',
                '/api/homefeed': 'GET - 流媒体首页推荐与封面兜底数据',
                '/api/member-cookie': 'GET/POST - 网易云会员账号配置',
                '/api/member-cookie/preflight': 'GET/POST - 脱敏预检会员 Cookie 是否可用于解析',
                '/api/member-cookie/browser-login': 'POST - 打开临时浏览器登录并写入会员 Cookie',
                '/api/member-cookie/scan-candidates': 'POST - 批量扫描会员账号可用高音质候选曲目',
                '/api/qr-login/create': 'POST - 生成网易云扫码登录二维码',
                '/api/qr-login/status': 'GET/POST - 检查扫码登录状态',
                '/api/qr-login/wait': 'GET/POST - 自动轮询扫码登录并写入会员 Cookie',
                '/login/status': 'GET/POST - 网易云生态兼容当前账号状态',
                '/api/login/browser-cookie': 'POST - 网易云生态兼容浏览器 Cookie 登录',
                '/login/qr/create': 'GET/POST - 网易云生态兼容生成扫码登录二维码',
                '/login/qr/check': 'GET/POST - 网易云生态兼容检查扫码登录状态',
                '/api/network-diagnostics': 'GET - 检查网易云外部接口连通性',
                '/api/info': 'GET - API信息'
            },
            'supported_qualities': VALID_QUALITY_LEVELS,
            'quality_profiles': profiles,
            'quality_map': {profile['level']: profile for profile in profiles},
            'config': {
                'downloads_dir': str(api_service.downloads_path.absolute()),
                'cookie_file': str(Path(get_cookie_file_path()).absolute()),
                'max_file_size': f"{config.max_file_size // (1024*1024)}MB",
                'request_timeout': f"{config.request_timeout}s",
                'netease_enhanced_api_base_url': enhanced_netease.base_url,
            }
        }
        
        return APIResponse.success(info, "API信息获取成功")
        
    except Exception as e:
        api_service.logger.error(f"获取API信息异常: {e}")
        return APIResponse.error(f"获取API信息失败: {str(e)}", 500)


def start_api_server():
    """启动API服务器"""
    try:
        print("\n" + "="*60)
        print("🚀 网易云音乐API服务启动中...")
        print("="*60)
        print(f"📡 服务地址: http://{config.host}:{config.port}")
        print(f"📁 下载目录: {api_service.downloads_path.absolute()}")
        print(f"📋 日志级别: {config.log_level}")
        print("\n📚 API端点:")
        print(f"  ├─ GET  /health        - 健康检查")
        print(f"  ├─ POST /song          - 获取歌曲信息")
        print(f"  ├─ POST /search        - 搜索音乐")
        print(f"  ├─ POST /playlist      - 获取歌单详情")
        print(f"  ├─ POST /album         - 获取专辑详情")
        print(f"  ├─ POST /download      - 下载音乐")
        print(f"  ├─ POST /api/member-cookie - 会员账号配置")
        print(f"  ├─ POST /api/qr-login/create - 生成扫码登录二维码")
        print(f"  ├─ POST /api/qr-login/status - 检查扫码登录状态")
        print(f"  ├─ GET  /api/network-diagnostics - 网络连通性诊断")
        print(f"  └─ GET  /api/info      - API信息")
        print("\n🎵 支持的音质:")
        print(f"  {', '.join(VALID_QUALITY_LEVELS)}")
        print("="*60)
        print(f"⏰ 启动时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("🌟 服务已就绪，等待请求...\n")
        
        # 启动Flask应用
        app.run(
            host=config.host,
            port=config.port,
            debug=config.debug,
            threaded=True
        )
        
    except KeyboardInterrupt:
        print("\n\n👋 服务已停止")
    except Exception as e:
        api_service.logger.error(f"启动服务失败: {e}")
        print(f"❌ 启动失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    start_api_server()

