import tempfile
import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from tools import parse_self_check
from tools import v1_20260623_auto_cookie_login as auto_cookie_login


class ParseSelfCheckTests(unittest.TestCase):
    def test_cookie_status_reports_music_u(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            cookie_file.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf\n", encoding="utf-8")
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}):
                status = parse_self_check.cookie_status()

        self.assertTrue(status["configured"])
        self.assertTrue(status["has_music_u"])
        self.assertTrue(status["usable_for_member"])
        self.assertFalse(status["placeholder_cookie"])
        self.assertIn("MUSIC_U", status["present_keys"])

    def test_cookie_status_rejects_placeholder_music_u(self):
        status = parse_self_check.cookie_status_from_cookies({
            "MUSIC_U": "mock_music_u",
            "__csrf": "mock_csrf",
        })

        self.assertTrue(status["has_music_u"])
        self.assertTrue(status["placeholder_cookie"])
        self.assertFalse(status["usable_for_member"])

    def test_cookie_status_accepts_inline_cookie_without_leaking_values(self):
        status = parse_self_check.cookie_status("MUSIC_U=inline_music_u; __csrf=inline_csrf")

        self.assertEqual(status["source"], "argument")
        self.assertTrue(status["argument_cookie_used"])
        self.assertTrue(status["usable_for_member"])
        status_text = json.dumps(status, ensure_ascii=False)
        self.assertNotIn("inline_music_u", status_text)
        self.assertNotIn("inline_csrf", status_text)

    def test_check_network_requires_https_probe(self):
        with patch("tools.parse_self_check.check_tcp", return_value={
            "host": "unit",
            "port": 443,
            "reachable": True,
            "latency_ms": 1,
            "error": "",
        }), patch("tools.parse_self_check.check_https", side_effect=[
            {
                "url": "https://music.163.com/",
                "reachable": False,
                "status_code": None,
                "latency_ms": 1,
                "error": "WinError 10013 socket blocked",
            },
            {
                "url": "https://interface3.music.163.com/api/v3/song/detail",
                "reachable": False,
                "status_code": None,
                "latency_ms": 1,
                "error": "WinError 10013 socket blocked",
            },
        ]), patch("tools.parse_self_check.check_https_post", side_effect=[
            {
                "url": "https://music.163.com/weapi/login/qrcode/unikey",
                "method": "POST",
                "reachable": False,
                "status_code": None,
                "latency_ms": 1,
                "error": "WinError 10013 socket blocked",
            },
            {
                "url": "https://interface3.music.163.com/eapi/song/enhance/player/url/v1",
                "method": "POST",
                "reachable": False,
                "status_code": None,
                "latency_ms": 1,
                "error": "WinError 10013 socket blocked",
            },
        ]):
            status = parse_self_check.check_network()

        self.assertFalse(status["reachable"])
        self.assertTrue(status["network_blocked"])
        self.assertEqual(len(status["http_probes"]), 2)
        self.assertEqual(len(status["post_probes"]), 2)

    def test_check_parse_rejects_member_quality_without_cookie(self):
        with patch("tools.parse_self_check.load_cookies", return_value={}), \
                patch("tools.parse_self_check.name_v1") as name_mock, \
                patch("tools.parse_self_check.url_v1") as url_mock:
            result = parse_self_check.check_parse(185668, "lossless")

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MEMBER_COOKIE_MISSING")
        self.assertEqual(result["parse_status"], "missing_member_cookie")
        self.assertIn("MUSIC_U", result["failure_summary"])
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_check_parse_uses_inline_cookie_for_member_quality(self):
        with patch("tools.parse_self_check.load_cookies", return_value={}), \
                patch("tools.parse_self_check.name_v1", return_value={
                    "songs": [{"id": 185668, "name": "unit song", "ar": []}],
                }) as name_mock, \
                patch("tools.parse_self_check.url_v1", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 10}],
                }) as url_mock:
            result = parse_self_check.check_parse(
                185668,
                "lossless",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            )

        self.assertTrue(result["success"])
        self.assertTrue(result["quality_satisfied"])
        self.assertEqual(result["cookie_used"]["source"], "argument")
        name_mock.assert_called_once_with(185668, {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"})
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"})
        result_text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("inline_music_u", result_text)
        self.assertNotIn("inline_csrf", result_text)

    def test_check_parse_rejects_inline_placeholder_cookie(self):
        with patch("tools.parse_self_check.name_v1") as name_mock, \
                patch("tools.parse_self_check.url_v1") as url_mock:
            result = parse_self_check.check_parse(
                185668,
                "lossless",
                cookie="MUSIC_U=mock_music_u; __csrf=mock_csrf",
            )

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MEMBER_COOKIE_PLACEHOLDER")
        self.assertEqual(result["cookie_used"]["source"], "argument")
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_main_probe_account_invokes_account_probe_without_shadowing(self):
        args = Mock(
            song_id=33894312,
            level="lossless",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            download=False,
            download_dir="runtime/downloads",
            cookie=None,
            cookie_file=None,
            probe_account=True,
            output=None,
        )

        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"usable_for_member": True}), \
                patch("tools.parse_self_check.account_probe", return_value={
                    "checked": True,
                    "logged_in": True,
                }) as probe_mock, \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                }), \
                patch("tools.parse_self_check.sys.stdout", StringIO()):
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 0)
        probe_mock.assert_called_once_with(None, None)

    def test_check_parse_reports_resolved_url_metadata(self):
        with patch("tools.parse_self_check.load_cookies", return_value={"MUSIC_U": "unit"}), \
                patch("tools.parse_self_check.name_v1", return_value={
                    "songs": [{"id": 185668, "name": "晴天", "ar": [{"name": "周杰伦"}]}],
                }), \
                patch("tools.parse_self_check.url_v1", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.flac", "level": "standard", "type": "flac", "size": 10, "br": 999}],
                }):
            result = parse_self_check.check_parse(185668, "standard")

        self.assertTrue(result["success"])
        self.assertEqual(result["name"], "晴天")
        self.assertEqual(result["api_level"], "standard")
        self.assertEqual(result["parse_status"], "satisfied")
        self.assertEqual(result["failure_summary"], "")
        self.assertTrue(result["quality_satisfied"])
        self.assertFalse(result["quality_downgraded"])
        self.assertTrue(result["url_present"])

    def test_check_parse_reports_quality_downgrade(self):
        with patch("tools.parse_self_check.load_cookies", return_value={"MUSIC_U": "unit"}), \
                patch("tools.parse_self_check.name_v1", return_value={
                    "songs": [{"id": 185668, "name": "unit song", "ar": []}],
                }), \
                patch("tools.parse_self_check.url_v1", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.mp3", "level": "exhigh", "type": "mp3", "size": 10, "br": 320000}],
                }):
            result = parse_self_check.check_parse(185668, "lossless")

        self.assertTrue(result["success"])
        self.assertFalse(result["quality_satisfied"])
        self.assertTrue(result["quality_downgraded"])
        self.assertEqual(result["api_level"], "exhigh")
        self.assertEqual(result["parse_status"], "downgraded")
        self.assertIn("actual api_level exhigh", result["failure_summary"])
        self.assertIn("requested lossless", result["failure_summary"])

    def test_parse_summary_keeps_safe_attempt_diagnostics_without_url(self):
        summary = parse_self_check.summarize_parse_for_report({
            "success": True,
            "song_id": 185668,
            "requested_level": "lossless",
            "api_level": "lossless",
            "quality_satisfied": True,
            "quality_downgraded": False,
            "url": "https://example.test/song.flac",
            "parse_attempts": [{
                "transport": "eapi",
                "variant": "upstream_compatible",
                "has_url": True,
                "api_level": "lossless",
                "quality_satisfied": True,
                "quality_downgraded": False,
                "error": "",
            }],
        })

        self.assertEqual(summary["parse_attempts"][0]["variant"], "upstream_compatible")
        text = json.dumps(summary, ensure_ascii=False)
        self.assertNotIn("https://example.test/song.flac", text)

    def test_check_parse_includes_download_metadata(self):
        with patch("tools.parse_self_check.load_cookies", return_value={"MUSIC_U": "unit"}), \
                patch("tools.parse_self_check.name_v1", return_value={
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                        "dt": 240000,
                        "no": 2,
                    }],
                }), \
                patch("tools.parse_self_check.url_v1", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.mp3", "level": "standard", "type": "mp3", "size": 5}],
                }):
            result = parse_self_check.check_parse(185668, "standard")

        self.assertEqual(result["album"], "unit album")
        self.assertEqual(result["pic_url"], "https://example.test/pic.jpg")
        self.assertEqual(result["duration"], 240)
        self.assertEqual(result["track_number"], 2)

    def test_check_download_reports_local_file_evidence(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            downloaded = Path(tmpdir) / "downloaded.mp3"
            downloaded.write_bytes(b"audio")
            downloader = Mock()
            downloader.download_music_file.return_value = Mock(
                success=True,
                file_path=str(downloaded),
                file_size=5,
                error_message="",
            )
            parse_result = {
                "success": True,
                "song_id": 185668,
                "name": "unit song",
                "artist": "unit artist",
                "album": "unit album",
                "pic_url": "",
                "duration": 240,
                "track_number": 1,
                "url": "https://example.test/song.mp3",
                "type": "mp3",
                "size": 5,
                "api_level": "standard",
            }

            with patch("tools.parse_self_check.MusicDownloader", return_value=downloader) as downloader_cls:
                result = parse_self_check.check_download(parse_result, "standard", tmpdir)

        self.assertTrue(result["success"])
        self.assertEqual(result["file_size"], 5)
        self.assertTrue(result["file_path"].endswith("downloaded.mp3"))
        downloader_cls.assert_called_once_with(download_dir=tmpdir)
        downloader.download_music_file.assert_called_once()
        self.assertEqual(downloader.download_music_file.call_args.args[0], 185668)
        self.assertEqual(downloader.download_music_file.call_args.args[1], "standard")

    def test_check_download_skips_when_parse_has_no_url(self):
        result = parse_self_check.check_download({"success": False, "url": ""}, "standard", "runtime/downloads")

        self.assertFalse(result["success"])
        self.assertTrue(result["skipped"])
        self.assertIn("playable URL", result["reason"])

    def test_check_parse_reports_empty_url_diagnostics(self):
        with patch("tools.parse_self_check.load_cookies", return_value={"MUSIC_U": "unit"}), \
                patch("tools.parse_self_check.name_v1", return_value={
                    "songs": [{"id": 185668, "name": "blocked song", "ar": []}],
                    "privileges": [{"st": -200, "pl": 0, "dl": 0, "toast": True}],
                }), \
                patch("tools.parse_self_check.url_v1", return_value={
                    "code": 200,
                    "data": [{
                        "url": None,
                        "code": 404,
                        "level": None,
                        "freeTrialPrivilege": {"cannotListenReason": 1},
                    }],
                }):
            result = parse_self_check.check_parse(185668, "standard")

        self.assertFalse(result["success"])
        self.assertEqual(result["parse_status"], "unresolved")
        self.assertIn("playable URL", result["failure_summary"])
        self.assertEqual(result["failure_diagnostics"]["url_code"], 404)
        self.assertEqual(result["failure_diagnostics"]["free_trial_cannot_listen_reason"], 1)
        self.assertEqual(result["failure_diagnostics"]["privilege"]["st"], -200)

    def test_qr_login_writes_cookie_on_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            manager = Mock()
            manager.create_qr_login.return_value = {
                "success": True,
                "qr_key": "mock-key",
                "qr_url": "https://music.163.com/login?codekey=mock-key",
            }
            manager.check_qr_login.return_value = (803, {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.parse_self_check.QRLoginManager", return_value=manager):
                result = parse_self_check.qr_login(timeout=1, interval=0)

            self.assertTrue(result["success"])
            self.assertIn("MUSIC_U=unit_music_u", cookie_file.read_text(encoding="utf-8"))

    def test_write_cookie_rejects_placeholder_music_u_without_writing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            cookie_file.parent.mkdir(parents=True, exist_ok=True)

            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}):
                with self.assertRaises(ValueError):
                    parse_self_check.write_cookie({"MUSIC_U": "mock_music_u", "__csrf": "mock_csrf"})

            self.assertFalse(cookie_file.exists())

    def test_main_skips_external_steps_when_network_unreachable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "runtime" / "reports" / "v1_20260622_parse_self_check.json"
            args = Mock(
                song_id=185668,
                level="standard",
                qr_login=True,
                qr_timeout=1,
                qr_interval=0,
                download=True,
                download_dir="runtime/downloads",
                output=str(output_path),
            )
            with patch("tools.parse_self_check.parse_args", return_value=args), \
                    patch("tools.parse_self_check.check_network", return_value={
                        "reachable": False,
                        "network_blocked": True,
                        "python_executable": "python.exe",
                        "firewall_helper": "tools/allow-python-outbound.ps1",
                        "probes": [],
                        "remediation_steps": ["allow python.exe"],
                    }), \
                    patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": False}), \
                    patch("tools.parse_self_check.check_parse") as parse_mock, \
                    patch("tools.parse_self_check.qr_login") as qr_mock, \
                    patch("tools.parse_self_check.check_download") as download_mock:
                exit_code = parse_self_check.main()

            self.assertEqual(exit_code, 1)
            self.assertTrue(output_path.exists())
            self.assertEqual(json.loads(output_path.read_text(encoding="utf-8"))["parse"]["reason"], "network is not reachable")
            parse_mock.assert_not_called()
            qr_mock.assert_not_called()
            download_mock.assert_not_called()

    def test_main_fails_and_skips_download_when_quality_is_downgraded(self):
        args = Mock(
            song_id=185668,
            level="lossless",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            download=True,
            download_dir="runtime/downloads",
            output=None,
        )
        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True}), \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": False,
                    "quality_downgraded": True,
                    "url": "https://example.test/song.mp3",
                }), \
                patch("tools.parse_self_check.check_download") as download_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 1)
        download_mock.assert_not_called()

    def test_main_passes_and_downloads_when_quality_is_satisfied(self):
        args = Mock(
            song_id=185668,
            level="exhigh",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            download=True,
            download_dir="runtime/downloads",
            output=None,
        )
        parse_result = {
            "success": True,
            "quality_satisfied": True,
            "quality_downgraded": False,
            "url": "https://example.test/song.mp3",
        }
        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True}), \
                patch("tools.parse_self_check.check_parse", return_value=parse_result), \
                patch("tools.parse_self_check.check_download", return_value={"success": True}) as download_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 0)
        download_mock.assert_called_once_with(parse_result, "exhigh", "runtime/downloads")

    def test_main_normalizes_quality_alias_for_parse_and_download(self):
        args = Mock(
            song_id=185668,
            level="SQ",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            browser_login=False,
            download=True,
            download_dir="runtime/downloads",
            fallback_song_ids="",
            cookie=None,
            cookie_file=None,
            probe_account=False,
            output=None,
        )
        parse_result = {
            "success": True,
            "quality_satisfied": True,
            "quality_downgraded": False,
            "requested_level": "lossless",
            "api_level": "lossless",
            "url": "https://example.test/song.flac",
        }

        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True}), \
                patch("tools.parse_self_check.check_parse", return_value=parse_result) as parse_mock, \
                patch("tools.parse_self_check.check_download", return_value={"success": True}) as download_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 0)
        parse_mock.assert_called_once_with(185668, "lossless", None, None)
        download_mock.assert_called_once_with(parse_result, "lossless", "runtime/downloads")

    def test_main_downloads_fallback_candidate_when_primary_is_downgraded(self):
        args = Mock(
            song_id=33894312,
            level="lossless",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            download=True,
            download_dir="runtime/downloads",
            fallback_song_ids="185668",
            cookie=None,
            cookie_file=None,
            probe_account=False,
        )
        primary_parse = {
            "success": True,
            "song_id": 33894312,
            "requested_level": "lossless",
            "api_level": "standard",
            "quality_satisfied": False,
            "quality_downgraded": True,
            "url": "https://example.test/primary.mp3",
            "url_present": True,
        }
        fallback_parse = {
            "success": True,
            "song_id": 185668,
            "name": "fallback song",
            "requested_level": "lossless",
            "api_level": "lossless",
            "quality_satisfied": True,
            "quality_downgraded": False,
            "url": "https://example.test/candidate.flac",
            "url_present": True,
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "runtime" / "reports" / "v8_20260623_parse_self_check_fallback.json"
            args.output = str(output_path)
            with patch("tools.parse_self_check.parse_args", return_value=args), \
                    patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                    patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True, "usable_for_member": True}), \
                    patch("tools.parse_self_check.check_parse", side_effect=[primary_parse, fallback_parse]) as parse_mock, \
                    patch("tools.parse_self_check.check_download", return_value={"success": True}) as download_mock:
                exit_code = parse_self_check.main()

            report = json.loads(output_path.read_text(encoding="utf-8"))
            report_text = json.dumps(report, ensure_ascii=False)

        self.assertEqual(exit_code, 0)
        self.assertEqual([call.args[0] for call in parse_mock.call_args_list], [33894312, 185668])
        download_mock.assert_called_once_with(fallback_parse, "lossless", "runtime/downloads")
        self.assertEqual(report["effective_parse"]["song_id"], 185668)
        self.assertTrue(report["fallback_scan"]["found_usable_candidate"])
        self.assertNotIn("_selected_parse", report_text)
        self.assertNotIn("https://example.test/primary.mp3", report_text)
        self.assertNotIn("https://example.test/candidate.flac", report_text)

    def test_main_uses_saved_qr_cookie_after_qr_login_even_with_inline_cookie(self):
        args = Mock(
            song_id=185668,
            level="lossless",
            qr_login=True,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            download=False,
            download_dir="runtime/downloads",
            output=None,
            cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            cookie_file=None,
        )
        status_calls = []

        def fake_cookie_status(cookie=None, cookie_file=None):
            status_calls.append((cookie, cookie_file))
            if cookie:
                return {"source": "argument", "has_music_u": True, "usable_for_member": True}
            return {"source": "file", "has_music_u": True, "usable_for_member": True}

        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", side_effect=fake_cookie_status), \
                patch("tools.parse_self_check.qr_login", return_value={"success": True}), \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                    "requested_level": "lossless",
                    "api_level": "lossless",
                    "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
                }) as parse_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 0)
        self.assertEqual(status_calls[0], ("MUSIC_U=inline_music_u; __csrf=inline_csrf", None))
        self.assertEqual(status_calls[1], (None, None))
        parse_mock.assert_called_once_with(185668, "lossless", None, None)

    def test_main_uses_saved_browser_cookie_after_browser_login(self):
        args = Mock(
            song_id=185668,
            level="lossless",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            browser_login=True,
            browser_timeout=1,
            browser_executable=None,
            browser_url="https://music.163.com/#/login",
            download=False,
            download_dir="runtime/downloads",
            output=None,
            cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            cookie_file=None,
            probe_account=True,
        )
        status_calls = []

        def fake_cookie_status(cookie=None, cookie_file=None):
            status_calls.append((cookie, cookie_file))
            if cookie:
                return {"source": "argument", "has_music_u": True, "usable_for_member": True}
            return {"source": "file", "has_music_u": True, "usable_for_member": True}

        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", side_effect=fake_cookie_status), \
                patch("tools.parse_self_check.browser_login", return_value={"success": True, "method": "browser_cookie"}) as browser_mock, \
                patch("tools.parse_self_check.account_probe", return_value={"checked": True, "logged_in": True}) as probe_mock, \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                    "requested_level": "lossless",
                    "api_level": "lossless",
                    "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
                }) as parse_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 0)
        self.assertEqual(status_calls[0], ("MUSIC_U=inline_music_u; __csrf=inline_csrf", None))
        self.assertEqual(status_calls[1], (None, None))
        browser_mock.assert_called_once_with(1, None, "https://music.163.com/#/login")
        probe_mock.assert_called_once_with(None, None)
        parse_mock.assert_called_once_with(185668, "lossless", None, None)

    def test_main_keeps_inline_cookie_when_qr_login_does_not_succeed(self):
        args = Mock(
            song_id=185668,
            level="lossless",
            qr_login=True,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            download=False,
            download_dir="runtime/downloads",
            output=None,
            cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            cookie_file=None,
        )
        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True, "usable_for_member": True}), \
                patch("tools.parse_self_check.qr_login", return_value={"success": False, "stage": "timeout"}), \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                    "requested_level": "lossless",
                    "api_level": "lossless",
                    "cookie_used": {"source": "argument", "has_music_u": True, "usable_for_member": True},
                }) as parse_mock:
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 1)
        parse_mock.assert_called_once_with(
            185668,
            "lossless",
            "MUSIC_U=inline_music_u; __csrf=inline_csrf",
            None,
        )

    def test_auto_cookie_login_attempts_when_qr_probe_reachable(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
        )
        network = {
            "reachable": False,
            "post_probes": [
                {"url": "https://music.163.com/weapi/login/qrcode/unikey", "reachable": True},
                {"url": "https://interface3.music.163.com/eapi/song/enhance/player/url/v1", "reachable": False},
            ],
        }

        with patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                patch("tools.v1_20260623_auto_cookie_login.check_network", return_value=network), \
                patch("tools.v1_20260623_auto_cookie_login.cookie_status", side_effect=[
                    {"usable_for_member": False},
                    {"usable_for_member": True},
                ]), \
                patch("tools.v1_20260623_auto_cookie_login.qr_login", return_value={"success": True}) as qr_mock:
            exit_code = auto_cookie_login.main()

        self.assertEqual(exit_code, 0)
        qr_mock.assert_called_once_with(1, 0, None)

    def test_auto_cookie_login_skips_when_qr_probe_unreachable(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
        )
        network = {
            "reachable": False,
            "post_probes": [
                {"url": "https://music.163.com/weapi/login/qrcode/unikey", "reachable": False},
            ],
        }

        with patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                patch("tools.v1_20260623_auto_cookie_login.check_network", return_value=network), \
                patch("tools.v1_20260623_auto_cookie_login.cookie_status", return_value={"usable_for_member": False}), \
                patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
            exit_code = auto_cookie_login.main()

        self.assertEqual(exit_code, 1)
        qr_mock.assert_not_called()

    def test_auto_cookie_login_force_skips_network_preflight(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=True,
            cookie=None,
        )

        with patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                patch("tools.v1_20260623_auto_cookie_login.cookie_status", side_effect=[
                    {"usable_for_member": False},
                    {"usable_for_member": True},
                ]), \
                patch("tools.v1_20260623_auto_cookie_login.qr_login", return_value={"success": True}) as qr_mock:
            exit_code = auto_cookie_login.main()

        self.assertEqual(exit_code, 0)
        network_mock.assert_not_called()
        qr_mock.assert_called_once_with(1, 0, None)

    def test_auto_cookie_login_persists_manual_cookie_without_network(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
                exit_code = auto_cookie_login.main()

            self.assertEqual(exit_code, 0)
            self.assertIn("MUSIC_U=manual_music_u", cookie_file.read_text(encoding="utf-8"))
            self.assertIn("os=pc", cookie_file.read_text(encoding="utf-8"))
            network_mock.assert_not_called()
            qr_mock.assert_not_called()

    def test_auto_cookie_login_manual_cookie_report_is_masked(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v1_20260623_cookie_login.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args):
                exit_code = auto_cookie_login.main()

            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn('"method": "manual_cookie"', report_text)
        self.assertNotIn("manual_music_u", report_text)
        self.assertNotIn("manual_csrf", report_text)

    def test_auto_cookie_login_persists_cookie_from_stdin(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie=None,
            cookie_file=None,
            cookie_stdin=True,
            verify_account=False,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.sys.stdin", StringIO("MUSIC_U=stdin_music_u; __csrf=stdin_csrf")), \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
                exit_code = auto_cookie_login.main()

            saved_cookie = cookie_file.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("MUSIC_U=stdin_music_u", saved_cookie)
        self.assertIn("os=pc", saved_cookie)
        network_mock.assert_not_called()
        qr_mock.assert_not_called()

    def test_auto_cookie_login_persists_cookie_from_source_file_without_leaking_report(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie=None,
            cookie_stdin=False,
            verify_account=False,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            source_path = Path(tmpdir) / "netease-cookie.txt"
            source_path.write_text("MUSIC_U=file_music_u; __csrf=file_csrf", encoding="utf-8")
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v2_20260623_cookie_file_login.json"
            args.cookie_file = str(source_path)
            args.output = str(output_path)

            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
                exit_code = auto_cookie_login.main()

            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertNotIn("file_music_u", report_text)
        self.assertNotIn("file_csrf", report_text)
        network_mock.assert_not_called()
        qr_mock.assert_not_called()

    def test_auto_cookie_login_persists_cookie_from_environment(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie=None,
            cookie_file=None,
            cookie_stdin=False,
            verify_account=False,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            env = {
                "COOKIE_FILE": str(cookie_file),
                "NETEASE_COOKIE": "MUSIC_U=env_music_u; __csrf=env_csrf",
            }
            with patch.dict("os.environ", env, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
                exit_code = auto_cookie_login.main()

            saved_cookie = cookie_file.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("MUSIC_U=env_music_u", saved_cookie)
        network_mock.assert_not_called()
        qr_mock.assert_not_called()

    def test_browser_cookie_extraction_filters_netease_cookie_values(self):
        cookies = auto_cookie_login.extract_netease_cookies([
            {"domain": ".music.163.com", "name": "MUSIC_U", "value": "browser_music_u"},
            {"domain": ".music.163.com", "name": "__csrf", "value": "browser_csrf"},
            {"domain": ".example.test", "name": "MUSIC_U", "value": "wrong_domain"},
            {"domain": ".music.126.net", "name": "NMTID", "value": "browser_nmtid"},
        ])

        self.assertEqual(cookies["MUSIC_U"], "browser_music_u")
        self.assertEqual(cookies["__csrf"], "browser_csrf")
        self.assertEqual(cookies["NMTID"], "browser_nmtid")
        self.assertNotEqual(cookies["MUSIC_U"], "wrong_domain")

    def test_browser_cookie_extraction_prefers_music_domain_for_duplicate_names(self):
        cookies = auto_cookie_login.extract_netease_cookies([
            {"domain": ".music.163.com", "name": "MUSIC_U", "value": "music_domain_music_u"},
            {"domain": ".163.com", "name": "MUSIC_U", "value": "root_domain_music_u"},
            {"domain": ".music.126.net", "name": "MUSIC_U", "value": "asset_domain_music_u"},
        ])

        self.assertEqual(cookies["MUSIC_U"], "music_domain_music_u")

    def test_browser_cookie_extraction_ignores_expired_netease_cookies(self):
        cookies = auto_cookie_login.extract_netease_cookies([
            {"domain": ".music.163.com", "name": "MUSIC_U", "value": "expired_music_u", "expires": 1},
            {"domain": ".music.163.com", "name": "__csrf", "value": "live_csrf", "expires": -1},
        ])

        self.assertNotIn("MUSIC_U", cookies)
        self.assertEqual(cookies["__csrf"], "live_csrf")

    def test_browser_cookie_login_uses_temporary_profile_only(self):
        launched = {}
        process = Mock()
        process.poll.return_value = None
        process.wait.return_value = 0

        def fake_popen(command, **kwargs):
            launched["command"] = command
            launched["kwargs"] = kwargs
            return process

        with tempfile.TemporaryDirectory() as tmpdir:
            browser_path = Path(tmpdir) / "chrome.exe"
            browser_path.write_text("", encoding="utf-8")
            with patch("tools.v1_20260623_auto_cookie_login.reserve_local_port", return_value=9222), \
                    patch("tools.v1_20260623_auto_cookie_login.wait_for_cdp_page", return_value="ws://127.0.0.1:9222/devtools/page/1"), \
                    patch("tools.v1_20260623_auto_cookie_login.get_browser_cookies", return_value=[]), \
                    patch("tools.v1_20260623_auto_cookie_login.subprocess.Popen", side_effect=fake_popen), \
                    patch("tools.v1_20260623_auto_cookie_login.shutil.rmtree") as rmtree_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.time.sleep"):
                result = auto_cookie_login.browser_cookie_login(10, str(browser_path), "https://music.163.com/#/login")

        command = launched["command"]
        user_data_args = [item for item in command if str(item).startswith("--user-data-dir=")]
        self.assertFalse(result["success"])
        self.assertEqual(len(user_data_args), 1)
        self.assertIn("netease-cookie-login-", user_data_args[0])
        self.assertNotIn("--profile-directory=Default", command)
        self.assertNotIn("--user-data-dir", command)
        rmtree_mock.assert_called_once()

    def test_auto_cookie_login_browser_mode_writes_cookie_without_leaking_report(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            browser_login=True,
            browser_timeout=1,
            browser_executable=None,
            browser_url="https://music.163.com/#/login",
            cookie=None,
            cookie_file=None,
            cookie_stdin=False,
            verify_account=True,
            verify_parse=False,
            song_id=33894312,
            level="lossless",
            download=False,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v5_20260623_browser_cookie_login.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.browser_cookie_login", return_value={
                        "success": True,
                        "method": "browser_cookie",
                        "cookie_count": 3,
                        "has_music_u": True,
                        "cookies": {
                            "MUSIC_U": "browser_music_u",
                            "__csrf": "browser_csrf",
                            "NMTID": "browser_nmtid",
                        },
                    }) as browser_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }) as probe_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock:
                exit_code = auto_cookie_login.main()

            saved_cookie = cookie_file.read_text(encoding="utf-8")
            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn("MUSIC_U=browser_music_u", saved_cookie)
        self.assertIn("os=pc", saved_cookie)
        self.assertIn('"method": "browser_cookie"', report_text)
        self.assertNotIn("browser_music_u", report_text)
        self.assertNotIn("browser_csrf", report_text)
        browser_mock.assert_called_once()
        probe_mock.assert_called_once_with()
        qr_mock.assert_not_called()
        network_mock.assert_not_called()

    def test_auto_cookie_login_writes_default_masked_report(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            browser_login=True,
            browser_timeout=1,
            browser_executable=None,
            browser_url="https://music.163.com/#/login",
            cookie=None,
            cookie_file=None,
            cookie_stdin=False,
            verify_account=True,
            verify_parse=False,
            song_id=33894312,
            level="lossless",
            download=False,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.browser_cookie_login", return_value={
                        "success": True,
                        "method": "browser_cookie",
                        "cookie_count": 2,
                        "has_music_u": True,
                        "cookies": {
                            "MUSIC_U": "browser_music_u",
                            "__csrf": "browser_csrf",
                        },
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }):
                exit_code = auto_cookie_login.main()

            reports = list((Path(tmpdir) / "runtime" / "reports").glob("v1_*_auto_cookie_login_report.json"))
            self.assertEqual(len(reports), 1)
            report_text = reports[0].read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        self.assertIn('"method": "browser_cookie"', report_text)
        self.assertNotIn("browser_music_u", report_text)
        self.assertNotIn("browser_csrf", report_text)

    def test_auto_cookie_login_browser_mode_restores_previous_cookie_when_verify_fails(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            browser_login=True,
            browser_timeout=1,
            browser_executable=None,
            browser_url="https://music.163.com/#/login",
            cookie=None,
            cookie_file=None,
            cookie_stdin=False,
            verify_account=True,
            verify_parse=False,
            song_id=33894312,
            level="lossless",
            download=False,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            cookie_file.write_text("MUSIC_U=existing_music_u; __csrf=existing_csrf\n", encoding="utf-8")
            output_path = Path(tmpdir) / "runtime" / "reports" / "v6_20260623_browser_cookie_rollback.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.browser_cookie_login", return_value={
                        "success": True,
                        "method": "browser_cookie",
                        "cookie_count": 2,
                        "has_music_u": True,
                        "cookies": {
                            "MUSIC_U": "expired_browser_music_u",
                            "__csrf": "expired_browser_csrf",
                        },
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": False,
                        "error_code": "NETEASE_ACCOUNT_UNCONFIRMED",
                    }):
                exit_code = auto_cookie_login.main()

            restored_cookie_text = cookie_file.read_text(encoding="utf-8")
            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 1)
        self.assertIn("MUSIC_U=existing_music_u", restored_cookie_text)
        self.assertIn('"restored_previous_cookie": true', report_text)
        self.assertNotIn("expired_browser_music_u", report_text)
        self.assertNotIn("existing_music_u", report_text)

    def test_auto_cookie_login_rejects_placeholder_manual_cookie(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=mock_music_u; __csrf=mock_csrf",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.check_network") as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.qr_login") as qr_mock:
                exit_code = auto_cookie_login.main()

            self.assertFalse(cookie_file.exists())

        self.assertEqual(exit_code, 1)
        network_mock.assert_not_called()
        qr_mock.assert_not_called()

    def test_auto_cookie_login_verify_account_fails_for_unconfirmed_cookie_without_leaking_values(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
            verify_account=True,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v1_20260623_cookie_login_verify.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": False,
                        "reachable": True,
                        "error_code": "NETEASE_ACCOUNT_UNCONFIRMED",
                        "message": "current Cookie was not confirmed by NetEase",
                        "cookie": {
                            "has_music_u": True,
                            "usable_for_member": True,
                            "present_keys": ["MUSIC_U", "__csrf"],
                        },
                    }) as probe_mock:
                exit_code = auto_cookie_login.main()

            report_text = output_path.read_text(encoding="utf-8")
            cookie_exists = cookie_file.exists()

        self.assertEqual(exit_code, 1)
        self.assertFalse(cookie_exists)
        probe_mock.assert_called_once_with()
        self.assertIn('"account_probe"', report_text)
        self.assertIn('"restored_previous_cookie": false', report_text)
        self.assertNotIn("manual_music_u", report_text)
        self.assertNotIn("manual_csrf", report_text)

    def test_auto_cookie_login_restores_previous_cookie_when_manual_verify_fails(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=expired_music_u; __csrf=expired_csrf",
            cookie_file=None,
            cookie_stdin=False,
            verify_account=True,
            verify_parse=False,
            song_id=33894312,
            level="lossless",
            download=False,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            cookie_file.write_text("MUSIC_U=existing_music_u; __csrf=existing_csrf\n", encoding="utf-8")
            output_path = Path(tmpdir) / "runtime" / "reports" / "v4_20260623_cookie_login_restore.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": False,
                        "reachable": True,
                        "error_code": "NETEASE_ACCOUNT_UNCONFIRMED",
                        "message": "current Cookie was not confirmed by NetEase",
                    }):
                exit_code = auto_cookie_login.main()

            report_text = output_path.read_text(encoding="utf-8")
            restored_cookie_text = cookie_file.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 1)
        self.assertIn("MUSIC_U=existing_music_u", restored_cookie_text)
        self.assertIn('"restored_previous_cookie": true', report_text)
        self.assertNotIn("expired_music_u", report_text)
        self.assertNotIn("existing_music_u", report_text)

    def test_auto_cookie_login_verify_parse_download_after_manual_cookie(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
            cookie_file=None,
            cookie_stdin=False,
            verify_account=False,
            verify_parse=True,
            song_id=33894312,
            level="lossless",
            download=True,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v8_20260623_verify_parse_redacted.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.login_network_report", return_value={"reachable": True}) as network_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }) as probe_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.check_parse", return_value={
                        "success": True,
                        "quality_satisfied": True,
                        "quality_downgraded": False,
                        "song_id": 33894312,
                        "url": "https://example.test/song.flac",
                    }) as parse_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.check_download", return_value={
                        "success": True,
                        "file_path": str(Path(tmpdir) / "song.flac"),
                    }) as download_mock:
                exit_code = auto_cookie_login.main()
            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 0)
        network_mock.assert_called_once()
        probe_mock.assert_called_once_with()
        parse_mock.assert_called_once_with(33894312, "lossless")
        download_mock.assert_called_once()
        self.assertIn('"url_present": true', report_text)
        self.assertNotIn("https://example.test/song.flac", report_text)

    def test_auto_cookie_login_normalizes_quality_alias_for_verify_parse(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
            cookie_file=None,
            cookie_stdin=False,
            browser_login=False,
            verify_account=True,
            verify_parse=True,
            song_id=33894312,
            fallback_song_ids="",
            level="999000",
            download=True,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            args.output = str(Path(tmpdir) / "runtime" / "reports" / "v5_20260623_cookie_login_quality_alias.json")
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.login_network_report", return_value={"reachable": True}), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.check_parse", return_value={
                        "success": True,
                        "quality_satisfied": True,
                        "quality_downgraded": False,
                        "song_id": 33894312,
                        "requested_level": "lossless",
                        "api_level": "lossless",
                        "url": "https://example.test/song.flac",
                    }) as parse_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.check_download", return_value={"success": True}) as download_mock:
                exit_code = auto_cookie_login.main()

        self.assertEqual(exit_code, 0)
        parse_mock.assert_called_once_with(33894312, "lossless")
        download_mock.assert_called_once()
        self.assertEqual(download_mock.call_args.args[1], "lossless")

    def test_auto_cookie_login_verify_parse_blocks_downgraded_quality_download(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
            cookie_file=None,
            cookie_stdin=False,
            verify_account=False,
            verify_parse=True,
            song_id=33894312,
            level="lossless",
            download=True,
            download_dir="runtime/downloads",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v3_20260623_verify_parse_downgraded.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.login_network_report", return_value={"reachable": True}), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.check_parse", return_value={
                        "success": True,
                        "quality_satisfied": False,
                        "quality_downgraded": True,
                        "requested_level": "lossless",
                        "api_level": "standard",
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.check_download") as download_mock:
                exit_code = auto_cookie_login.main()

            report_text = output_path.read_text(encoding="utf-8")

        self.assertEqual(exit_code, 1)
        download_mock.assert_not_called()
        self.assertIn('"quality_downgraded": true', report_text)
        self.assertIn('"skipped": true', report_text)
        self.assertNotIn("manual_music_u", report_text)
        self.assertNotIn("manual_csrf", report_text)

    def test_auto_cookie_login_verify_parse_downloads_fallback_candidate(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie="MUSIC_U=manual_music_u; __csrf=manual_csrf",
            cookie_file=None,
            cookie_stdin=False,
            verify_account=False,
            verify_parse=True,
            song_id=33894312,
            fallback_song_ids="185668",
            level="lossless",
            download=True,
            download_dir="runtime/downloads",
        )
        primary_parse = {
            "success": True,
            "quality_satisfied": False,
            "quality_downgraded": True,
            "requested_level": "lossless",
            "api_level": "standard",
            "song_id": 33894312,
            "url": "https://example.test/primary.mp3",
            "url_present": True,
        }
        fallback_parse = {
            "success": True,
            "quality_satisfied": True,
            "quality_downgraded": False,
            "requested_level": "lossless",
            "api_level": "lossless",
            "song_id": 185668,
            "name": "fallback song",
            "url": "https://example.test/candidate.flac",
            "url_present": True,
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            output_path = Path(tmpdir) / "runtime" / "reports" / "v7_20260623_verify_parse_fallback.json"
            args.output = str(output_path)
            with patch.dict("os.environ", {"COOKIE_FILE": str(cookie_file)}, clear=False), \
                    patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                    patch("tools.v1_20260623_auto_cookie_login.login_network_report", return_value={"reachable": True}), \
                    patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                        "checked": True,
                        "logged_in": True,
                    }), \
                    patch("tools.v1_20260623_auto_cookie_login.check_parse", side_effect=[
                        primary_parse,
                        fallback_parse,
                    ]) as parse_mock, \
                    patch("tools.v1_20260623_auto_cookie_login.check_download", return_value={
                        "success": True,
                        "file_path": str(Path(tmpdir) / "candidate.flac"),
                    }) as download_mock:
                exit_code = auto_cookie_login.main()

            report = json.loads(output_path.read_text(encoding="utf-8"))
            report_text = json.dumps(report, ensure_ascii=False)

        self.assertEqual(exit_code, 0)
        self.assertEqual([call.args[0] for call in parse_mock.call_args_list], [33894312, 185668])
        download_mock.assert_called_once()
        self.assertEqual(download_mock.call_args.args[0]["song_id"], 185668)
        self.assertTrue(report["fallback_scan"]["found_usable_candidate"])
        self.assertEqual(report["fallback_scan"]["selected_song_id"], 185668)
        self.assertNotIn("_selected_parse", report_text)
        self.assertNotIn("https://example.test/primary.mp3", report_text)
        self.assertNotIn("https://example.test/candidate.flac", report_text)
        self.assertNotIn("manual_music_u", report_text)

    def test_auto_cookie_login_verify_parse_after_qr_login(self):
        args = Mock(
            timeout=1,
            interval=0,
            qr_image_output=None,
            output=None,
            force=False,
            cookie=None,
            cookie_file=None,
            cookie_stdin=False,
            verify_account=False,
            verify_parse=True,
            song_id=33894312,
            level="lossless",
            download=True,
            download_dir="runtime/downloads",
        )
        network = {
            "reachable": True,
            "post_probes": [
                {"url": "https://music.163.com/weapi/login/qrcode/unikey", "reachable": True},
            ],
        }

        with patch("tools.v1_20260623_auto_cookie_login.parse_args", return_value=args), \
                patch("tools.v1_20260623_auto_cookie_login.login_network_report", return_value=network), \
                patch("tools.v1_20260623_auto_cookie_login.cookie_status", side_effect=[
                    {"usable_for_member": False},
                    {"usable_for_member": True},
                ]), \
                patch("tools.v1_20260623_auto_cookie_login.qr_login", return_value={"success": True}) as qr_mock, \
                patch("tools.v1_20260623_auto_cookie_login.account_probe", return_value={
                    "checked": True,
                    "logged_in": True,
                }) as probe_mock, \
                patch("tools.v1_20260623_auto_cookie_login.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                    "quality_downgraded": False,
                    "song_id": 33894312,
                    "url": "https://example.test/song.flac",
                }) as parse_mock, \
                patch("tools.v1_20260623_auto_cookie_login.check_download", return_value={"success": True}) as download_mock:
            exit_code = auto_cookie_login.main()

        self.assertEqual(exit_code, 0)
        qr_mock.assert_called_once_with(1, 0, None)
        probe_mock.assert_called_once_with()
        parse_mock.assert_called_once_with(33894312, "lossless")
        download_mock.assert_called_once()

    def test_self_check_probe_account_participates_in_exit_code(self):
        args = Mock(
            song_id=185668,
            level="lossless",
            qr_login=False,
            qr_timeout=1,
            qr_interval=0,
            qr_image_output=None,
            download=False,
            download_dir="runtime/downloads",
            cookie=None,
            cookie_file=None,
            probe_account=True,
            output=None,
        )

        with patch("tools.parse_self_check.parse_args", return_value=args), \
                patch("tools.parse_self_check.check_network", return_value={"reachable": True}), \
                patch("tools.parse_self_check.cookie_status", return_value={"has_music_u": True, "usable_for_member": True}), \
                patch("tools.parse_self_check.account_probe", return_value={"checked": True, "logged_in": False}), \
                patch("tools.parse_self_check.check_parse", return_value={
                    "success": True,
                    "quality_satisfied": True,
                }):
            exit_code = parse_self_check.main()

        self.assertEqual(exit_code, 1)

    def test_auto_cookie_login_uses_login_specific_network_remediation(self):
        with patch("tools.v1_20260623_auto_cookie_login.check_network", return_value={
            "reachable": False,
            "remediation_steps": ["Run again with --qr-login after network.reachable becomes true."],
        }):
            network = auto_cookie_login.login_network_report()

        self.assertEqual(network["remediation_steps"], ["Run this login command again after network access is allowed."])


if __name__ == "__main__":
    unittest.main()
