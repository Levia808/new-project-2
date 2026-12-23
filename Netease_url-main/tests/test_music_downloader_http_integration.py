import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch

import requests
from music_downloader import MusicDownloader, MusicInfo


class FixtureState:
    def __init__(self):
        self.lock = threading.Lock()
        self.counts = Counter()
        self.media = {}
        self.cover = b"synthetic cover bytes"
        self.blocked_payload = b"B" * 16384
        self.blocked_started = threading.Event()
        self.concurrent_started = threading.Event()
        self.release = threading.Event()
        self.concurrent_routes = set()

    def reset(self):
        with self.lock:
            self.counts.clear()
            self.concurrent_routes.clear()
        self.blocked_started.clear()
        self.concurrent_started.clear()
        self.release.clear()

    def count(self, route):
        with self.lock:
            self.counts[route] += 1
            return self.counts[route]


class LocalFixtureServer:
    def __init__(self):
        self.state = FixtureState()
        state = self.state

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _format, *_args):
                pass

            def reply(self, status, body=b"", headers=None):
                self.send_response(status)
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)
                    self.wfile.flush()

            def reply_blocked(self, route, body):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body[:8192])
                self.wfile.flush()
                if route == "/blocked":
                    state.blocked_started.set()
                else:
                    with state.lock:
                        state.concurrent_routes.add(route)
                        if len(state.concurrent_routes) == 2:
                            state.concurrent_started.set()
                state.release.wait(10)
                try:
                    self.wfile.write(body[8192:])
                    self.wfile.flush()
                except OSError:
                    pass

            def do_GET(self):
                route = urlsplit(self.path).path
                count = state.count(route)
                if route == "/error" or (route == "/retry" and count == 1):
                    self.reply(500, b"synthetic server error")
                    return
                if route == "/partial":
                    body = b"partial-data"
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes 0-{len(body)-1}/{len(body)+5}")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if route in ("/short", "/interrupted"):
                    body = b"short-body"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body) + 7))
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    self.close_connection = True
                    try:
                        self.connection.shutdown(socket.SHUT_WR)
                    except OSError:
                        pass
                    return
                if route == "/timeout":
                    body = b"timeout-body"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    time.sleep(0.5)
                    try:
                        self.wfile.write(body)
                        self.wfile.flush()
                    except OSError:
                        pass
                    return
                if route == "/chunked":
                    chunks = [b"chunk-one-", b"chunk-two-", b"chunk-three"]
                    self.send_response(200)
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    for chunk in chunks:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii") + chunk + b"\r\n")
                        self.wfile.flush()
                    self.wfile.write(b"0\r\n\r\n")
                    return
                if route == "/blocked":
                    self.reply_blocked(route, state.blocked_payload)
                    return
                if route in ("/concurrent/a", "/concurrent/b"):
                    body = b"A" * 16384 if route.endswith("/a") else b"Z" * 16384
                    self.reply_blocked(route, body)
                    return
                if route == "/cover.jpg":
                    self.reply(200, state.cover, {"Content-Type": "image/jpeg"})
                    return
                if route.startswith("/media/"):
                    body = state.media.get(route.removeprefix("/media/"))
                    if body is None:
                        self.reply(404, b"missing fixture")
                        return
                    self.reply(200, body, {"Content-Type": "application/octet-stream"})
                    return
                body = b"normal-audio-fixture-" * 512
                self.reply(200, body, {"Content-Type": "audio/mpeg"})

        class QuietThreadingHTTPServer(ThreadingHTTPServer):
            def handle_error(self, _request, _client_address):
                pass

        self.server = QuietThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.state.release.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)


class DownloaderHTTPIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = LocalFixtureServer()

    @classmethod
    def tearDownClass(cls):
        cls.http.close()

    def setUp(self):
        self.http.state.reset()
        self.temp = tempfile.TemporaryDirectory(prefix="aria-downloader-http-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.downloader = MusicDownloader(download_dir=str(self.root), ffmpeg_path="fixture-ffmpeg")
        self.info = self.make_info()

    def make_info(self, route="/ok", *, size=None, artist="Synthetic Artist", title="Synthetic Track", file_type="mp3"):
        return MusicInfo(
            id=731,
            name=title,
            artists=artist,
            album="Synthetic Album",
            pic_url="",
            duration=1,
            track_number=1,
            download_url=f"{self.http.base_url}{route}?token=synthetic-only",
            file_type=file_type,
            file_size=size if size is not None else len(b"normal-audio-fixture-" * 512),
            quality="standard",
        )

    def download(self, info=None, downloader=None):
        with patch.object(downloader or self.downloader, "_write_metadata_with_ffmpeg", return_value=True):
            return (downloader or self.downloader).download_music_file(
                (info or self.info).id, music_info=info or self.info
            )

    def assert_clean_temps(self):
        self.assertEqual(list(self.root.rglob("*.part.*")), [])
        self.assertEqual(list(self.root.rglob("*.tagging.*")), [])

    def test_http_200_chinese_name_and_repeat_download(self):
        info = self.make_info(artist="测试歌手", title="晴天 - live", route="/ok")
        result = self.download(info)
        self.assertTrue(result.success, result.error_message)
        target = Path(result.file_path)
        self.assertTrue(target.is_file())
        self.assertIn("测试歌手", target.name)
        self.assertEqual(target.read_bytes(), b"normal-audio-fixture-" * 512)
        second = self.download(info)
        self.assertTrue(second.success, second.error_message)
        self.assertEqual(second.file_path, result.file_path)
        self.assertEqual(self.http.state.counts["/ok"], 1)
        self.assert_clean_temps()

    def test_chunked_transfer_is_saved_without_corruption(self):
        body = b"chunk-one-chunk-two-chunk-three"
        info = self.make_info("/chunked", size=len(body))
        result = self.download(info)
        self.assertTrue(result.success, result.error_message)
        self.assertEqual(Path(result.file_path).read_bytes(), body)
        self.assert_clean_temps()

    def test_http_errors_partial_and_interrupted_length_fail_closed(self):
        for route in ("/error", "/partial", "/short", "/interrupted"):
            with self.subTest(route=route):
                info = self.make_info(route)
                target = self.downloader._build_file_path(info)
                result = self.download(info)
                self.assertFalse(result.success)
                self.assertFalse(target.exists())
                self.assert_clean_temps()

    def test_request_timeout_is_bounded_and_cleans_temporary_file(self):
        info = self.make_info("/timeout")
        real_get = requests.get

        def short_timeout(*args, **kwargs):
            kwargs["timeout"] = (0.1, 0.1)
            return real_get(*args, **kwargs)

        target = self.downloader._build_file_path(info)
        with patch("music_downloader.requests.get", side_effect=short_timeout), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg", return_value=True):
            result = self.downloader.download_music_file(info.id, music_info=info)
        self.assertFalse(result.success)
        self.assertFalse(target.exists())
        self.assert_clean_temps()

    def test_existing_file_survives_failed_replacement_and_explicit_retry(self):
        info = self.make_info("/retry", size=1000)
        target = self.downloader._build_file_path(info)
        prior = b"previous-file-must-survive"
        target.write_bytes(prior)
        failed = self.download(info)
        self.assertFalse(failed.success)
        self.assertEqual(target.read_bytes(), prior)

        info.file_size = len(b"normal-audio-fixture-" * 512)
        retried = self.download(info)
        self.assertTrue(retried.success, retried.error_message)
        self.assertNotEqual(target.read_bytes(), prior)
        self.assertEqual(self.http.state.counts["/retry"], 2)
        self.assert_clean_temps()

    def test_final_path_is_not_visible_until_atomic_commit(self):
        payload = self.http.state.blocked_payload
        info = self.make_info("/blocked", size=len(payload))
        target = self.downloader._build_file_path(info)
        with patch.object(self.downloader, "_write_metadata_with_ffmpeg", return_value=True):
            executor = __import__("concurrent.futures").futures.ThreadPoolExecutor(max_workers=1)
            self.addCleanup(executor.shutdown, wait=True)
            future = executor.submit(self.downloader.download_music_file, info.id, music_info=info)
            self.assertTrue(self.http.state.blocked_started.wait(3), "fixture server did not reach gated response")
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline and not list(self.root.glob(".*.part.*")):
                time.sleep(0.01)
            self.assertFalse(target.exists())
            self.assertTrue(list(self.root.glob(".*.part.*")))
            self.http.state.release.set()
            result = future.result(timeout=5)
        self.assertTrue(result.success, result.error_message)
        self.assertEqual(target.read_bytes(), payload)
        self.assert_clean_temps()

    def test_concurrent_same_target_downloads_remain_whole_files(self):
        size = 16384
        infos = [
            self.make_info("/concurrent/a", size=size),
            self.make_info("/concurrent/b", size=size),
        ]
        target = self.downloader._build_file_path(infos[0])
        with patch.object(self.downloader, "_write_metadata_with_ffmpeg", return_value=True):
            executor = __import__("concurrent.futures").futures.ThreadPoolExecutor(max_workers=2)
            self.addCleanup(executor.shutdown, wait=True)
            futures = [executor.submit(self.downloader.download_music_file, info.id, music_info=info) for info in infos]
            self.assertTrue(self.http.state.concurrent_started.wait(3), "both concurrent responses did not start")
            self.http.state.release.set()
            results = [future.result(timeout=5) for future in futures]
        self.assertTrue(all(result.success for result in results), [r.error_message for r in results])
        self.assertIn(target.read_bytes(), (b"A" * size, b"Z" * size))
        self.assert_clean_temps()

    def test_metadata_failure_does_not_publish_and_preserves_previous_file(self):
        info = self.make_info("/ok", size=99999)
        target = self.downloader._build_file_path(info)
        target.write_bytes(b"prior-known-file")
        with patch.object(self.downloader, "_write_metadata_with_ffmpeg", return_value=False):
            result = self.downloader.download_music_file(info.id, music_info=info)
        self.assertFalse(result.success)
        self.assertFalse(result.file_path)
        self.assertEqual(target.read_bytes(), b"prior-known-file")
        self.assert_clean_temps()

    def test_download_directory_switch_and_path_traversal_characters(self):
        nested = self.root / "custom" / "下载目录"
        downloader = MusicDownloader(download_dir=str(nested), ffmpeg_path="fixture-ffmpeg")
        info = self.make_info("/ok", artist="../../outside", title="../..\\secret")
        result = self.download(info, downloader)
        self.assertTrue(result.success, result.error_message)
        target = Path(result.file_path)
        self.assertEqual(target.parent, nested)
        self.assertEqual(list(nested.iterdir()), [target])
        self.assertEqual(target.resolve().parent, nested.resolve())
        self.assertNotIn("/", target.name)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "QA FFmpeg/FFprobe unavailable")
class FFmpegDownloadIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_dir = tempfile.TemporaryDirectory(prefix="aria-audio-fixture-")
        cls.fixture_root = Path(cls.fixture_dir.name)
        cls.inputs = {
            "mp3": cls.fixture_root / "tone.mp3",
            "flac": cls.fixture_root / "tone.flac",
            "m4a": cls.fixture_root / "tone.m4a",
        }
        commands = [
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "3", "-ac", "2", "-c:a", "libmp3lame", "-q:a", "7", str(cls.inputs["mp3"])],
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=660:sample_rate=44100", "-t", "3", "-ac", "2", "-c:a", "flac", str(cls.inputs["flac"])],
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=44100", "-t", "3", "-ac", "2", "-c:a", "aac", "-b:a", "128k", str(cls.inputs["m4a"])],
        ]
        for command in commands:
            subprocess.run(command, check=True, capture_output=True, text=True)
        cls.cover = cls.fixture_root / "cover.jpg"
        subprocess.run([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=red:s=64x64:d=0.1", "-frames:v", "1", str(cls.cover),
        ], check=True, capture_output=True, text=True)
        cls.http = LocalFixtureServer()
        cls.http.state.media = {path.name: path.read_bytes() for path in cls.inputs.values()}
        cls.http.state.cover = cls.cover.read_bytes()

    def setUp(self):
        self.http.state.reset()
        self.temp = tempfile.TemporaryDirectory(prefix="aria-audio-output-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.http.close()
        cls.fixture_dir.cleanup()

    def test_mp3_flac_and_aac_in_m4a_are_tagged_covered_and_fully_decodable(self):
        expected_codec = {"mp3": "mp3", "flac": "flac", "m4a": "aac"}
        for file_type, source in self.inputs.items():
            with self.subTest(container=file_type, codec=expected_codec[file_type]):
                info = MusicInfo(
                    id=920 + len(file_type),
                    name=f"Phase6G {file_type} 测试音频",
                    artists="Aria QA Artist",
                    album="Aria QA Album",
                    pic_url=f"{self.http.base_url}/cover.jpg",
                    duration=3000,
                    track_number=2,
                    download_url=f"{self.http.base_url}/media/{source.name}",
                    file_type=file_type,
                    file_size=source.stat().st_size,
                    quality="standard",
                )
                out = self.root / file_type
                cover_requests_before = self.http.state.counts["/cover.jpg"]
                downloader = MusicDownloader(download_dir=str(out), ffmpeg_path=shutil.which("ffmpeg"))
                result = downloader.download_music_file(info.id, music_info=info)
                self.assertTrue(result.success, result.error_message)
                output = Path(result.file_path)
                self.assertEqual(output.suffix, ".m4a" if file_type == "m4a" else f".{file_type}")
                self.assertGreater(output.stat().st_size, source.stat().st_size // 2)

                probe = subprocess.run([
                    "ffprobe", "-v", "error", "-show_entries",
                    "format=duration,format_name,size:format_tags=title,artist,album:stream=codec_name,sample_rate,channels:stream_disposition=attached_pic",
                    "-of", "json", str(output),
                ], check=True, capture_output=True, text=True)
                data = json.loads(probe.stdout)
                audio = next(stream for stream in data["streams"] if stream["codec_name"] == expected_codec[file_type])
                self.assertEqual(audio["sample_rate"], "44100")
                self.assertEqual(audio["channels"], 2)
                self.assertTrue(any(int(stream.get("disposition", {}).get("attached_pic", 0)) == 1 for stream in data["streams"]))
                duration = float(data["format"]["duration"])
                self.assertGreaterEqual(duration, 2.8)
                self.assertLessEqual(duration, 3.2)
                tags = data.get("format", {}).get("tags", {})
                self.assertEqual(tags.get("title"), info.name)
                self.assertEqual(tags.get("artist"), info.artists)
                self.assertEqual(tags.get("album"), info.album)
                subprocess.run([
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(output),
                    "-map", "0:a:0", "-f", "null", "-",
                ], check=True, capture_output=True, text=True)
                self.assertEqual(self.http.state.counts["/cover.jpg"], cover_requests_before + 1)
                self.assertEqual(list(out.rglob("*.part.*")), [])
                self.assertEqual(list(out.rglob("*.tagging.*")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)