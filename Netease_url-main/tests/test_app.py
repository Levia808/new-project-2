import unittest
import os
import json
import tempfile
import logging
from io import BytesIO
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import unquote
from unittest.mock import Mock, patch

import main
from music_api import APIConstants, APIException, CryptoUtils, NeteaseAPI, QRLoginManager
import music_api
from music_downloader import DownloadException, DownloadResult, MusicDownloader, MusicInfo
from tools import parse_self_check


class AppRegressionTests(unittest.TestCase):
    def setUp(self):
        self.client = main.app.test_client()
        self.tmpdir = tempfile.TemporaryDirectory()
        self.cookie_path = Path(self.tmpdir.name) / "runtime" / "config" / "cookie.txt"
        self.cookie_path.parent.mkdir(parents=True, exist_ok=True)
        self.original_cookie = self.cookie_path.read_text(encoding="utf-8") if self.cookie_path.exists() else None
        self.original_cookie_file_env = os.environ.get("COOKIE_FILE")
        os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def tearDown(self):
        if self.original_cookie_file_env is None:
            os.environ.pop("COOKIE_FILE", None)
        else:
            os.environ["COOKIE_FILE"] = self.original_cookie_file_env
        if self.original_cookie is None:
            self.cookie_path.unlink(missing_ok=True)
        else:
            self.cookie_path.write_text(self.original_cookie, encoding="utf-8")
        self.tmpdir.cleanup()

    def test_qr_create_returns_data_url_without_network(self):
        with patch.object(main.QRLoginManager, "create_qr_login", return_value={
            "success": True,
            "qr_key": "mock-key",
            "qr_provider": "eapi",
            "qr_url": "https://music.163.com/login?codekey=mock-key",
            "app_qr_url": "orpheus://orpheus/login?codekey=mock-key",
        }):
            response = self.client.post("/api/qr-login/create")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["qr_key"], "mock-key")
        self.assertEqual(payload["data"]["qr_provider"], "eapi")
        self.assertEqual(payload["data"]["qr_url"], "https://music.163.com/login?codekey=mock-key")
        self.assertEqual(payload["data"]["qr_text"], "https://music.163.com/login?codekey=mock-key")
        self.assertEqual(payload["data"]["app_qr_url"], "orpheus://orpheus/login?codekey=mock-key")
        self.assertEqual(payload["data"]["qr_scan_url"], "https://music.163.com/login?codekey=mock-key")
        self.assertTrue(payload["data"]["qr_image"].startswith(("data:image/png;base64,", "data:image/svg+xml;base64,")))
        self.assertIn("/api/qr-login/image?text=", payload["data"]["qr_image_url"])

    def test_qr_image_endpoint_returns_png_for_allowed_login_payload(self):
        response = self.client.get("/api/qr-login/image", query_string={
            "text": "https://music.163.com/login?codekey=mock-key",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"].split(";")[0], "image/png")
        self.assertTrue(response.get_data().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_qr_image_endpoint_rejects_non_login_payload(self):
        response = self.client.get("/api/qr-login/image", query_string={
            "text": "https://example.test/not-a-login",
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "QR_IMAGE_TEXT_NOT_ALLOWED")

    def test_api_info_returns_structured_quality_metadata(self):
        response = self.client.get("/api/info")

        self.assertEqual(response.status_code, 200)
        info = response.get_json()["data"]
        profiles = info["quality_profiles"]
        quality_map = info["quality_map"]
        self.assertEqual(info["supported_qualities"], main.VALID_QUALITY_LEVELS)
        self.assertEqual([profile["level"] for profile in profiles], main.VALID_QUALITY_LEVELS)
        self.assertEqual(quality_map["standard"]["entitlement"], "free")
        self.assertFalse(quality_map["standard"]["requires_member"])
        self.assertEqual(quality_map["lossless"]["icon"], "SQ")
        self.assertTrue(quality_map["lossless"]["requires_member"])
        self.assertIn("FLAC", quality_map["lossless"]["description"])
        self.assertEqual(quality_map["sky"]["icon"], "360")
        self.assertEqual(quality_map["jymaster"]["name"], "超清母带")
        self.assertTrue(all(profile["supported"] for profile in profiles))
        self.assertIn("/song/url/v1", info["endpoints"])
        self.assertIn("/song/detail", info["endpoints"])
        self.assertIn("/lyric/new", info["endpoints"])
        self.assertIn("/playlist/detail", info["endpoints"])
        self.assertIn("/playlist/track/all", info["endpoints"])
        self.assertIn("/album/detail", info["endpoints"])
        self.assertIn("/album/songs", info["endpoints"])
        self.assertIn("/artist/top/song", info["endpoints"])
        self.assertIn("/artists", info["endpoints"])
        self.assertIn("/toplist/detail", info["endpoints"])
        self.assertIn("/comment/music", info["endpoints"])
        self.assertIn("/cloudsearch", info["endpoints"])
        self.assertIn("/search/get", info["endpoints"])
        self.assertIn("/login/status", info["endpoints"])
        self.assertIn("/api/member-cookie/browser-login", info["endpoints"])
        self.assertIn("/api/login/browser-cookie", info["endpoints"])
        self.assertIn("/login/qr/create", info["endpoints"])
        self.assertIn("/login/qr/check", info["endpoints"])

    def test_common_quality_aliases_normalize_to_api_levels(self):
        self.assertEqual(music_api.normalize_quality_level("SQ"), "lossless")
        self.assertEqual(music_api.normalize_quality_level("Hi-Res"), "hires")
        self.assertEqual(music_api.normalize_quality_level("320kbps"), "exhigh")
        self.assertEqual(music_api.normalize_quality_level("Dolby Atmos"), "dolby")
        self.assertEqual(music_api.normalize_quality_level("Master"), "jymaster")

    def test_quality_satisfaction_keeps_spatial_formats_exact(self):
        self.assertTrue(music_api.is_quality_satisfied("lossless", "hires"))
        self.assertTrue(music_api.is_quality_satisfied("hires", "jymaster"))
        self.assertTrue(music_api.is_quality_satisfied("standard", "dolby"))
        self.assertFalse(music_api.is_quality_satisfied("dolby", "hires"))
        self.assertFalse(music_api.is_quality_satisfied("dolby", "vivid"))
        self.assertFalse(music_api.is_quality_satisfied("lossless", "sky"))
        self.assertFalse(music_api.is_quality_satisfied("sky", "jymaster"))

    def test_parse_cookie_string_accepts_cookie_header_line(self):
        cookies = music_api.parse_cookie_string(
            "Cookie: MUSIC_U=header_music_u; __csrf=header_csrf; NMTID=header_nmtid"
        )

        self.assertEqual(cookies["MUSIC_U"], "header_music_u")
        self.assertEqual(cookies["__csrf"], "header_csrf")
        self.assertEqual(cookies["NMTID"], "header_nmtid")

    def test_parse_cookie_string_accepts_utf8_bom(self):
        cookies = music_api.parse_cookie_string(
            "\ufeffMUSIC_U=bom_music_u; __csrf=bom_csrf"
        )

        self.assertEqual(cookies["MUSIC_U"], "bom_music_u")
        self.assertEqual(cookies["__csrf"], "bom_csrf")

    def test_parse_cookie_string_extracts_cookie_from_copied_request_headers(self):
        cookies = music_api.parse_cookie_string(
            "GET / HTTP/1.1\n"
            "Host: music.163.com\n"
            "User-Agent: unit\n"
            "Cookie: MUSIC_U=multi_music_u; __csrf=multi_csrf\n"
            "Accept: */*"
        )

        self.assertEqual(cookies, {
            "MUSIC_U": "multi_music_u",
            "__csrf": "multi_csrf",
        })

    def test_parse_cookie_string_extracts_cookie_from_copied_curl(self):
        cookies = music_api.parse_cookie_string(
            "curl 'https://music.163.com/' \\\n"
            "  -H \"User-Agent: unit\" \\\n"
            "  -H \"Cookie: MUSIC_U=curl_music_u; __csrf=curl_csrf; NMTID=curl_nmtid\""
        )

        self.assertEqual(cookies["MUSIC_U"], "curl_music_u")
        self.assertEqual(cookies["__csrf"], "curl_csrf")
        self.assertEqual(cookies["NMTID"], "curl_nmtid")

    def test_parse_cookie_string_extracts_cookie_from_set_cookie_header(self):
        cookies = music_api.parse_cookie_string(
            "Set-Cookie: MUSIC_U=set_cookie_music_u; Expires=Wed, 21 Oct 2030 07:28:00 GMT; Path=/; HttpOnly, "
            "__csrf=set_cookie_csrf; Path=/; Secure"
        )

        self.assertEqual(cookies["MUSIC_U"], "set_cookie_music_u")
        self.assertEqual(cookies["__csrf"], "set_cookie_csrf")
        self.assertNotIn("Expires", cookies)
        self.assertNotIn("Path", cookies)
        self.assertNotIn("HttpOnly", cookies)

    def test_parse_cookie_string_extracts_cookie_from_multiline_set_cookie_headers(self):
        cookies = music_api.parse_cookie_string(
            "HTTP/1.1 200 OK\n"
            "Set-Cookie: MUSIC_U=multi_set_music_u; Path=/; HttpOnly\n"
            "Set-Cookie: NMTID=multi_set_nmtid; Max-Age=31536000; Path=/\n"
            "Content-Type: application/json"
        )

        self.assertEqual(cookies["MUSIC_U"], "multi_set_music_u")
        self.assertEqual(cookies["NMTID"], "multi_set_nmtid")
        self.assertNotIn("Max-Age", cookies)

    def test_qr_create_fills_missing_login_links(self):
        with patch.object(main.QRLoginManager, "create_qr_login", return_value={
            "success": True,
            "qr_key": "mock-key",
            "qr_provider": "eapi",
        }):
            response = self.client.post("/api/qr-login/create")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["qr_url"], "https://music.163.com/login?codekey=mock-key")
        self.assertEqual(payload["data"]["qr_text"], "https://music.163.com/login?codekey=mock-key")
        self.assertEqual(payload["data"]["app_qr_url"], "orpheus://orpheus/login?codekey=mock-key")
        self.assertEqual(payload["data"]["qr_scan_url"], "https://music.163.com/login?codekey=mock-key")

    def test_netease_login_status_alias_reports_logged_out_without_profile_probe(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.account_profile") as profile_mock:
            response = self.client.get("/login/status")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertFalse(payload["data"]["loggedIn"])
        self.assertIsNone(payload["data"]["profile"])
        self.assertFalse(payload["data"]["cookie"]["ready_for_parse"])
        profile_mock.assert_not_called()

    def test_netease_login_status_alias_uses_current_member_cookie(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}) as profile_mock:
            response = self.client.post("/api/login/status")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["data"]["loggedIn"])
        self.assertEqual(payload["data"]["profile"]["nickname"], "unit user")
        self.assertEqual(payload["data"]["account"]["userId"], 123)
        profile_mock.assert_called_once()
        self.assertEqual(profile_mock.call_args.args[0]["MUSIC_U"], "unit_music_u")

    def test_netease_login_status_reports_unconfirmed_cookie_without_leaking_values(self):
        self.cookie_path.write_text("MUSIC_U=expired_music_u; __csrf=expired_csrf", encoding="utf-8")
        with patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")) as profile_mock:
            response = self.client.post("/api/login/status")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertFalse(payload["data"]["loggedIn"])
        self.assertTrue(payload["data"]["cookie"]["ready_for_parse"])
        self.assertTrue(payload["data"]["account_probe"]["checked"])
        self.assertFalse(payload["data"]["account_probe"]["logged_in"])
        self.assertEqual(payload["data"]["account_probe"]["error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
        self.assertIsNone(payload["data"]["profile"])
        profile_mock.assert_called_once()
        self.assertNotIn("expired_music_u", response.get_data(as_text=True))
        self.assertNotIn("expired_csrf", response.get_data(as_text=True))

    def test_netease_qr_aliases_reuse_current_login_flow(self):
        with patch.object(main.QRLoginManager, "create_qr_login", return_value={
            "success": True,
            "qr_key": "mock-key",
            "qr_provider": "weapi",
        }):
            create_response = self.client.get("/login/qr/create")

        self.assertEqual(create_response.status_code, 200)
        self.assertEqual(create_response.get_json()["data"]["qr_provider"], "weapi")

        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "qr_music_u", "__csrf": "qr_csrf"},
        )) as check_mock:
            check_response = self.client.get("/api/login/qr/check?key=mock-key&provider=weapi&probe_account=false")

        self.assertEqual(check_response.status_code, 200)
        payload = check_response.get_json()
        self.assertEqual(payload["data"]["login_status"], "success")
        self.assertTrue(payload["data"]["member"]["cookie"]["ready_for_parse"])
        check_mock.assert_called_once_with("mock-key", "weapi")

    def test_parse_self_check_qr_login_writes_scan_image(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            qr_file = Path(tmpdir) / "v1_20260622_qr_login.png"
            manager = Mock()
            manager.create_qr_login.return_value = {
                "success": True,
                "qr_key": "mock-key",
                "qr_url": "https://music.163.com/login?codekey=mock-key",
            }
            manager.check_qr_login.return_value = (
                803,
                {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"},
            )

            with patch.object(parse_self_check, "QRLoginManager", return_value=manager), \
                    patch.object(parse_self_check, "write_cookie") as write_cookie_mock, \
                    patch.object(parse_self_check, "cookie_status", return_value={"has_music_u": True}):
                result = parse_self_check.qr_login(1, 0, str(qr_file))

            self.assertTrue(result["success"])
            self.assertTrue(result["qr_image"]["success"])
            self.assertEqual(result["qr_image"]["file_path"], str(qr_file.absolute()))
            self.assertTrue(qr_file.exists())
            write_cookie_mock.assert_called_once()

    def test_parse_self_check_reports_cookie_used_for_parse(self):
        with patch.object(parse_self_check, "load_cookies", return_value={"MUSIC_U": "unit_music_u"}), \
                patch.object(parse_self_check, "name_v1", return_value={
                    "code": 200,
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album"},
                    }],
                }), \
                patch.object(parse_self_check, "url_v1", return_value={
                    "code": 200,
                    "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard"}],
                }):
            result = parse_self_check.check_parse(185668, "standard")

        self.assertTrue(result["success"])
        self.assertTrue(result["cookie_used"]["has_music_u"])
        self.assertEqual(result["cookie_used"]["present_keys"], ["MUSIC_U"])

    def test_index_is_offline_first_and_not_cached(self):
        response = self.client.get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertNotIn('href="http://', html)
        self.assertNotIn('href="https://', html)
        self.assertNotIn('src="http://', html)
        self.assertNotIn('src="https://', html)

    def test_health_external_probe_is_opt_in(self):
        with patch("main.name_v1") as name_mock:
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("external_api", response.get_json()["data"])
        name_mock.assert_not_called()

    def test_health_readiness_probe_skips_diagnostics(self):
        with patch("main.load_cookies", return_value={}) as load_cookies, patch("main.shutil.which", return_value=None) as which:
            response = self.client.get("/health?probe=ready")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"], {"service": "running"})
        load_cookies.assert_not_called()
        which.assert_not_called()

    def test_health_reports_runtime_resource_status(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        runtime = response.get_json()["data"]["runtime"]
        self.assertGreaterEqual(runtime["pid"], 1)
        self.assertGreaterEqual(runtime["uptime_seconds"], 0)
        self.assertIn("working_set_bytes", runtime)
        self.assertIn("log_bytes", runtime)
        self.assertIn("log_size_formatted", runtime)

    def test_health_external_probe_reports_failure(self):
        with patch("main.name_v1", side_effect=APIException("network blocked")):
            response = self.client.get("/health?check_external=1")

        self.assertEqual(response.status_code, 200)
        external = response.get_json()["data"]["external_api"]
        self.assertFalse(external["reachable"])
        self.assertEqual(external["error_code"], "NETEASE_API_FAILED")
        self.assertIn("network blocked", external["detail"])

    def test_health_external_probe_classifies_socket_block(self):
        with patch("main.name_v1", side_effect=APIException("WinError 10013 socket blocked")):
            response = self.client.get("/health?check_external=1")

        self.assertEqual(response.status_code, 200)
        external = response.get_json()["data"]["external_api"]
        self.assertFalse(external["reachable"])
        self.assertEqual(external["error_code"], "EXTERNAL_NETWORK_BLOCKED")

    def test_load_env_file_does_not_override_existing_process_env(self):
        original_port = os.environ.get("PORT")
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                env_file = Path(tmpdir) / ".env"
                env_file.write_text("PORT=6123\nCOOKIE_FILE='data/cookie.txt'\n# ignored\n", encoding="utf-8")
                os.environ["PORT"] = "7000"
                os.environ.pop("COOKIE_FILE", None)

                main.load_env_file(str(env_file))

                self.assertEqual(os.environ["PORT"], "7000")
                self.assertEqual(os.environ["COOKIE_FILE"], "data/cookie.txt")
        finally:
            if original_port is None:
                os.environ.pop("PORT", None)
            else:
                os.environ["PORT"] = original_port
            os.environ.pop("COOKIE_FILE", None)

    def test_api_config_reads_log_rotation_env(self):
        original_max = os.environ.get("LOG_MAX_BYTES")
        original_count = os.environ.get("LOG_BACKUP_COUNT")
        try:
            os.environ["LOG_MAX_BYTES"] = "4096"
            os.environ["LOG_BACKUP_COUNT"] = "5"

            config = main.APIConfig.from_env()

            self.assertEqual(config.log_max_bytes, 4096)
            self.assertEqual(config.log_backup_count, 5)
        finally:
            if original_max is None:
                os.environ.pop("LOG_MAX_BYTES", None)
            else:
                os.environ["LOG_MAX_BYTES"] = original_max
            if original_count is None:
                os.environ.pop("LOG_BACKUP_COUNT", None)
            else:
                os.environ["LOG_BACKUP_COUNT"] = original_count

    def test_logger_uses_rotating_file_handler(self):
        logger = logging.getLogger('music_api')
        original_handlers = list(logger.handlers)
        try:
            for handler in original_handlers:
                logger.removeHandler(handler)
            with tempfile.TemporaryDirectory() as tmpdir:
                log_file = Path(tmpdir) / "music_api.log"
                config = main.APIConfig(
                    log_file=str(log_file),
                    log_max_bytes=1024,
                    log_backup_count=2,
                )
                service = main.MusicAPIService(config)

                rotating = [handler for handler in service.logger.handlers if isinstance(handler, RotatingFileHandler)]
                self.assertEqual(len(rotating), 1)
                self.assertIsInstance(rotating[0], main.SafeRotatingFileHandler)
                self.assertEqual(rotating[0].maxBytes, 1024)
                self.assertEqual(rotating[0].backupCount, 2)
                for handler in list(logger.handlers):
                    logger.removeHandler(handler)
                    handler.close()
        finally:
            for handler in list(logger.handlers):
                logger.removeHandler(handler)
                handler.close()
            for handler in original_handlers:
                logger.addHandler(handler)

    def test_safe_rotating_file_handler_suppresses_locked_rollover_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            handler = main.SafeRotatingFileHandler(Path(tmpdir) / "music_api.log", maxBytes=1, backupCount=1)
            record = logging.LogRecord("music_api", logging.INFO, __file__, 1, "unit", (), None)
            try:
                try:
                    raise PermissionError("locked")
                except PermissionError:
                    handler.handleError(record)
            finally:
                handler.close()

    def test_music_api_load_env_file_supports_cli_tools(self):
        original_cookie_file = os.environ.get("COOKIE_FILE")
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                env_file = Path(tmpdir) / ".env"
                env_file.write_text("COOKIE_FILE='cli-cookie.txt'\n", encoding="utf-8")
                os.environ.pop("COOKIE_FILE", None)

                music_api.load_env_file(str(env_file))

                self.assertEqual(os.environ["COOKIE_FILE"], "cli-cookie.txt")
        finally:
            if original_cookie_file is None:
                os.environ.pop("COOKIE_FILE", None)
            else:
                os.environ["COOKIE_FILE"] = original_cookie_file

    def test_load_cookies_can_use_legacy_root_cookie_file_when_explicit(self):
        legacy_path = Path("cookie.txt")
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        try:
            os.environ["COOKIE_FILE"] = str(legacy_path)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf\n", encoding="utf-8")

            cookies = music_api.load_cookies()

            self.assertEqual(music_api.get_cookie_file_path(), str(legacy_path))
            self.assertEqual(cookies["MUSIC_U"], "legacy_music_u")
            self.assertEqual(cookies["__csrf"], "legacy_csrf")
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")
            os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def test_default_cookie_path_uses_legacy_root_cookie_file_when_real(self):
        legacy_path = Path("cookie.txt")
        default_path = Path(music_api.DEFAULT_COOKIE_FILE)
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        original_default = default_path.read_text(encoding="utf-8") if default_path.exists() else None
        try:
            os.environ.pop("COOKIE_FILE", None)
            default_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf\n", encoding="utf-8")

            self.assertEqual(music_api.get_cookie_file_path(), music_api.LEGACY_COOKIE_FILE)
            self.assertEqual(music_api.load_cookies()["MUSIC_U"], "legacy_music_u")
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")
            if original_default is None:
                default_path.unlink(missing_ok=True)
            else:
                default_path.parent.mkdir(parents=True, exist_ok=True)
                default_path.write_text(original_default, encoding="utf-8")
            os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def test_member_cookie_write_uses_default_desktop_path_even_when_legacy_cookie_is_active(self):
        legacy_path = Path("cookie.txt")
        default_path = Path(music_api.DEFAULT_COOKIE_FILE)
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        original_default = default_path.read_text(encoding="utf-8") if default_path.exists() else None
        try:
            os.environ.pop("COOKIE_FILE", None)
            default_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf\n", encoding="utf-8")

            self.assertEqual(music_api.get_cookie_file_path(), music_api.LEGACY_COOKIE_FILE)
            self.assertEqual(music_api.get_cookie_write_file_path(), music_api.DEFAULT_COOKIE_FILE)

            main.api_service._write_member_cookie("MUSIC_U=new_music_u; __csrf=new_csrf")

            self.assertIn("MUSIC_U=new_music_u", default_path.read_text(encoding="utf-8"))
            self.assertIn("MUSIC_U=legacy_music_u", legacy_path.read_text(encoding="utf-8"))
            self.assertEqual(music_api.load_cookies()["MUSIC_U"], "new_music_u")
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")
            if original_default is None:
                default_path.unlink(missing_ok=True)
            else:
                default_path.parent.mkdir(parents=True, exist_ok=True)
                default_path.write_text(original_default, encoding="utf-8")
            os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def test_default_cookie_path_ignores_placeholder_legacy_root_cookie_file(self):
        legacy_path = Path("cookie.txt")
        default_path = Path(music_api.DEFAULT_COOKIE_FILE)
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        original_default = default_path.read_text(encoding="utf-8") if default_path.exists() else None
        try:
            os.environ.pop("COOKIE_FILE", None)
            default_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=mock_legacy_music_u; __csrf=legacy_csrf\n", encoding="utf-8")

            self.assertEqual(music_api.get_cookie_file_path(), music_api.DEFAULT_COOKIE_FILE)
            self.assertEqual(music_api.load_cookies(), {})
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")
            if original_default is None:
                default_path.unlink(missing_ok=True)
            else:
                default_path.parent.mkdir(parents=True, exist_ok=True)
                default_path.write_text(original_default, encoding="utf-8")
            os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def test_member_cookie_status_reports_importable_legacy_root_cookie(self):
        legacy_path = Path("cookie.txt")
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        try:
            self.cookie_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf; NMTID=legacy_nmtid\n", encoding="utf-8")

            response = self.client.get("/api/member-cookie")

            self.assertEqual(response.status_code, 200)
            cookie = response.get_json()["data"]["cookie"]
            legacy = cookie["ignored_legacy_cookie"]
            self.assertFalse(cookie["ready_for_parse"])
            self.assertTrue(legacy["ignored"])
            self.assertTrue(legacy["ready_for_import"])
            self.assertIn("MUSIC_U", legacy["present_keys"])
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")

    def test_member_cookie_status_uses_legacy_root_cookie_without_explicit_cookie_file(self):
        legacy_path = Path("cookie.txt")
        default_path = Path(music_api.DEFAULT_COOKIE_FILE)
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        original_default = default_path.read_text(encoding="utf-8") if default_path.exists() else None
        try:
            os.environ.pop("COOKIE_FILE", None)
            default_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf; NMTID=legacy_nmtid\n", encoding="utf-8")

            response = self.client.get("/api/member-cookie")

            self.assertEqual(response.status_code, 200)
            cookie = response.get_json()["data"]["cookie"]
            self.assertTrue(cookie["ready_for_parse"])
            self.assertEqual(Path(cookie["cookie_file"]).name, "cookie.txt")
            self.assertFalse(cookie["ignored_legacy_cookie"]["ignored"])
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")
            if original_default is None:
                default_path.unlink(missing_ok=True)
            else:
                default_path.parent.mkdir(parents=True, exist_ok=True)
                default_path.write_text(original_default, encoding="utf-8")
            os.environ["COOKIE_FILE"] = str(self.cookie_path)

    def test_member_cookie_probe_confirms_remote_account_without_leaking_cookie(self):
        self.cookie_path.write_text("MUSIC_U=probe_music_u; __csrf=probe_csrf", encoding="utf-8")

        with patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "unit user",
            "avatarUrl": "https://example.test/avatar.jpg",
            "vipType": 11,
            "raw": {"sensitive": "ignored"},
        }) as profile_mock:
            response = self.client.get("/api/member-cookie?probe=1")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["cookie"]["ready_for_parse"])
        self.assertTrue(payload["account_probe"]["checked"])
        self.assertTrue(payload["account_probe"]["logged_in"])
        self.assertEqual(payload["account_probe"]["profile"]["nickname"], "unit user")
        self.assertNotIn("raw", payload["account_probe"]["profile"])
        profile_mock.assert_called_once()
        self.assertNotIn("probe_music_u", response.get_data(as_text=True))
        self.assertNotIn("probe_csrf", response.get_data(as_text=True))

    def test_import_legacy_member_cookie_writes_active_cookie_path(self):
        legacy_path = Path("cookie.txt")
        original_legacy = legacy_path.read_text(encoding="utf-8") if legacy_path.exists() else None
        try:
            self.cookie_path.unlink(missing_ok=True)
            legacy_path.write_text("MUSIC_U=legacy_music_u; __csrf=legacy_csrf; NMTID=legacy_nmtid\n", encoding="utf-8")

            response = self.client.post("/api/member-cookie/import-legacy")

            self.assertEqual(response.status_code, 200)
            payload = response.get_json()["data"]
            self.assertTrue(payload["cookie"]["ready_for_parse"])
            self.assertTrue(payload["imported"]["imported"])
            text = self.cookie_path.read_text(encoding="utf-8")
            self.assertIn("MUSIC_U=legacy_music_u", text)
            self.assertIn("__csrf=legacy_csrf", text)
        finally:
            if original_legacy is None:
                legacy_path.unlink(missing_ok=True)
            else:
                legacy_path.write_text(original_legacy, encoding="utf-8")

    def test_qr_success_writes_cookie_for_parse(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "qr_music_u", "__csrf": "qr_csrf", "NMTID": "qr_nmtid"},
        )) as check_mock:
            response = self.client.post("/api/qr-login/status", json={
                "qr_key": "mock-key",
                "qr_provider": "eapi",
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["login_status"], "success")
        self.assertTrue(payload["data"]["member"]["cookie"]["ready_for_parse"])
        self.assertIn("MUSIC_U=qr_music_u", self.cookie_path.read_text(encoding="utf-8"))
        check_mock.assert_called_once_with("mock-key", "eapi")

    def test_qr_success_can_verify_parse_after_saving_cookie(self):
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                33894312: {"id": 33894312, "url": "https://example.test/primary.mp3", "level": "exhigh", "type": "mp3", "size": 4},
                185668: {"id": 185668, "url": "https://example.test/candidate.flac", "level": "lossless", "type": "flac", "size": 8},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "candidate.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
                803,
                {"MUSIC_U": "qr_music_u", "__csrf": "qr_csrf", "NMTID": "qr_nmtid"},
            )), patch("main.account_profile", return_value={"userId": 123, "nickname": "qr user"}), \
                    patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/qr-login/status", json={
                    "qr_key": "mock-key",
                    "qr_provider": "eapi",
                    "verify_parse": True,
                    "song_id": "33894312",
                    "level": "lossless",
                    "fallback_song_ids": "185668",
                    "download": True,
                })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertEqual(payload["verification_status"], "success")
        self.assertEqual(payload["verification"]["requested_song_id"], "33894312")
        self.assertEqual(payload["verification"]["song_id"], "185668")
        self.assertTrue(payload["verification"]["quality_satisfied"])
        self.assertEqual(download_calls[0][0], 185668)
        self.assertIn("MUSIC_U=qr_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertNotIn("qr_music_u", text)
        self.assertNotIn("qr_csrf", text)

    def test_qr_success_default_probe_confirms_account_without_leaking_cookie(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "qr_music_u", "__csrf": "qr_csrf", "NMTID": "qr_nmtid"},
        )), patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "qr user",
            "avatarUrl": "https://example.test/avatar.jpg",
            "vipType": 11,
            "raw": {"sensitive": "ignored"},
        }) as profile_mock:
            response = self.client.post("/api/qr-login/status", json={"qr_key": "mock-key", "qr_provider": "eapi"})

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertTrue(payload["member"]["account_probe"]["logged_in"])
        self.assertEqual(payload["member"]["account_probe"]["profile"]["nickname"], "qr user")
        self.assertNotIn("raw", payload["member"]["account_probe"]["profile"])
        self.assertNotIn("qr_music_u", text)
        self.assertNotIn("qr_csrf", text)
        profile_mock.assert_called_once()

    def test_login_cookie_bridge_uses_header_without_json_cookie_leak(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "qr_music_u", "__csrf": "qr_csrf"},
        )), patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "qr user",
        }):
            response = self.client.post("/api/qr-login/status", json={
                "qr_key": "mock-key",
                "probe_account": True,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertNotIn("yesplay_cookie", payload["data"])
        self.assertIn("MUSIC_U=qr_music_u", response.headers["X-YesPlay-Cookie"])
        self.assertNotIn("qr_music_u", response.get_data(as_text=True))

    def test_qr_success_default_probe_rolls_back_unconfirmed_cookie(self):
        self.cookie_path.write_text("MUSIC_U=existing_music_u; __csrf=existing_csrf", encoding="utf-8")
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "expired_qr_music_u", "__csrf": "expired_qr_csrf"},
        )), patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")):
            response = self.client.post("/api/qr-login/status", json={"qr_key": "mock-key", "qr_provider": "eapi"})

        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_ACCOUNT_UNCONFIRMED")
        self.assertTrue(payload["data"]["restored_previous_cookie"])
        self.assertIn("MUSIC_U=existing_music_u", self.cookie_path.read_text(encoding="utf-8"))
        text = response.get_data(as_text=True)
        self.assertNotIn("expired_qr_music_u", text)
        self.assertNotIn("existing_music_u", text)

    def test_qr_success_without_music_u_reports_cookie_missing(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(803, {"__csrf": "qr_csrf"})):
            response = self.client.post("/api/qr-login/status", json={"qr_key": "mock-key", "qr_provider": "eapi"})

        self.assertEqual(response.status_code, 409)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_COOKIE_MISSING")
        self.assertEqual(payload["data"]["login_status"], "success")
        self.assertFalse(self.cookie_path.exists())

    def test_qr_success_with_placeholder_music_u_is_not_saved(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "mock_music_u", "__csrf": "qr_csrf"},
        )):
            response = self.client.post("/api/qr-login/status", json={"qr_key": "mock-key", "qr_provider": "eapi"})

        self.assertEqual(response.status_code, 409)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_COOKIE_MISSING")
        self.assertIn("测试占位", payload["message"])
        self.assertFalse(self.cookie_path.exists())

    def test_qr_create_reports_network_blocked(self):
        with patch.object(main.QRLoginManager, "create_qr_login", return_value={
            "success": False,
            "message": "鐢熸垚浜岀淮鐮乲ey璇锋眰澶辫触: WinError 10013 socket blocked",
        }):
            response = self.client.post("/api/qr-login/create")

        self.assertEqual(response.status_code, 503)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "EXTERNAL_NETWORK_BLOCKED")
        self.assertIn("/api/network-diagnostics", payload["diagnostics_hint"])

    def test_qr_status_reports_network_blocked(self):
        with patch.object(main.QRLoginManager, "check_qr_login", side_effect=APIException("WinError 10013 socket blocked")):
            response = self.client.post("/api/qr-login/status", json={"qr_key": "mock-key"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error_code"], "EXTERNAL_NETWORK_BLOCKED")

    def test_qr_wait_polls_until_success_and_writes_cookie(self):
        with patch.object(main.QRLoginManager, "check_qr_login", side_effect=[
            (801, {}),
            (802, {}),
            (803, {"MUSIC_U": "auto_music_u", "__csrf": "auto_csrf", "NMTID": "auto_nmtid"}),
        ]) as check_mock, patch("main.time.sleep") as sleep_mock:
            response = self.client.post("/api/qr-login/wait", json={
                "qr_key": "mock-key",
                "qr_provider": "eapi",
                "timeout": 3,
                "interval": 0,
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["login_status"], "success")
        self.assertEqual(payload["data"]["polls"], 3)
        self.assertTrue(payload["data"]["member"]["cookie"]["ready_for_parse"])
        self.assertIn("MUSIC_U=auto_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertEqual(check_mock.call_count, 3)
        self.assertEqual(sleep_mock.call_count, 2)

    def test_qr_wait_default_probe_clears_unconfirmed_cookie(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
            803,
            {"MUSIC_U": "expired_wait_music_u", "__csrf": "expired_wait_csrf"},
        )), patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")):
            response = self.client.post("/api/qr-login/wait", json={
                "qr_key": "mock-key",
                "timeout": 1,
                "interval": 0,
            })

        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_ACCOUNT_UNCONFIRMED")
        self.assertTrue(payload["data"]["cleared_unverified_cookie"])
        self.assertFalse(self.cookie_path.exists())
        text = response.get_data(as_text=True)
        self.assertNotIn("expired_wait_music_u", text)
        self.assertNotIn("expired_wait_csrf", text)

    def test_qr_wait_success_without_music_u_does_not_write_cookie(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(803, {"__csrf": "auto_csrf"})):
            response = self.client.post("/api/qr-login/wait", json={
                "qr_key": "mock-key",
                "timeout": 1,
                "interval": 0,
            })

        self.assertEqual(response.status_code, 409)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_COOKIE_MISSING")
        self.assertFalse(self.cookie_path.exists())

    def test_qr_wait_times_out_without_cookie(self):
        with patch.object(main.QRLoginManager, "check_qr_login", return_value=(801, {})), \
                patch("main.time.monotonic", side_effect=[0, 0, 2]), \
                patch("main.time.sleep"):
            response = self.client.post("/api/qr-login/wait", json={
                "qr_key": "mock-key",
                "timeout": 1,
                "interval": 0,
            })

        self.assertEqual(response.status_code, 408)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QR_LOGIN_TIMEOUT")
        self.assertFalse(self.cookie_path.exists())

    def test_browser_cookie_login_writes_cookie_and_confirms_account_without_leaking_values(self):
        with patch("main.browser_cookie_login", return_value={
            "success": True,
            "method": "browser_cookie",
            "cookie_count": 3,
            "has_music_u": True,
            "cookies": {
                "MUSIC_U": "browser_music_u",
                "__csrf": "browser_csrf",
                "NMTID": "browser_nmtid",
            },
        }) as browser_mock, patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "browser user",
            "avatarUrl": "https://example.test/avatar.jpg",
            "vipType": 11,
            "raw": {"ignored": True},
        }) as profile_mock:
            response = self.client.post("/api/member-cookie/browser-login", json={
                "timeout": 20,
                "browser_url": "https://music.163.com/#/login",
            })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertEqual(payload["login_status"], "success")
        self.assertEqual(payload["browser_login"]["method"], "browser_cookie")
        self.assertTrue(payload["member"]["cookie"]["ready_for_parse"])
        self.assertTrue(payload["member"]["account_probe"]["logged_in"])
        self.assertEqual(payload["member"]["account_probe"]["profile"]["nickname"], "browser user")
        self.assertNotIn("raw", payload["member"]["account_probe"]["profile"])
        self.assertIn("MUSIC_U=browser_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertNotIn("browser_music_u", text)
        self.assertNotIn("browser_csrf", text)
        browser_mock.assert_called_once_with(20, None, "https://music.163.com/#/login")
        profile_mock.assert_called_once()

    def test_browser_cookie_login_can_skip_account_probe(self):
        with patch("main.browser_cookie_login", return_value={
            "success": True,
            "method": "browser_cookie",
            "cookie_count": 2,
            "has_music_u": True,
            "cookies": {
                "MUSIC_U": "browser_music_u",
                "__csrf": "browser_csrf",
            },
        }), patch("main.account_profile") as profile_mock:
            response = self.client.post("/api/login/browser-cookie", json={
                "timeout": 20,
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["member"]["cookie"]["ready_for_parse"])
        self.assertNotIn("account_probe", payload["member"])
        profile_mock.assert_not_called()

    def test_browser_cookie_login_can_verify_parse_with_fallback_candidate(self):
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                33894312: {"id": 33894312, "url": "https://example.test/primary.mp3", "level": "exhigh", "type": "mp3", "size": 4},
                185668: {"id": 185668, "url": "https://example.test/candidate.flac", "level": "lossless", "type": "flac", "size": 8},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "candidate.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.browser_cookie_login", return_value={
                "success": True,
                "method": "browser_cookie",
                "cookie_count": 2,
                "has_music_u": True,
                "cookies": {
                    "MUSIC_U": "browser_music_u",
                    "__csrf": "browser_csrf",
                },
            }), patch("main.account_profile", return_value={
                "userId": 123,
                "nickname": "browser user",
            }), patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/member-cookie/browser-login", json={
                    "timeout": 20,
                    "verify_parse": True,
                    "song_id": "33894312",
                    "level": "lossless",
                    "fallback_song_ids": "185668",
                    "download": True,
                })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertEqual(payload["login_status"], "success")
        self.assertEqual(payload["verification_status"], "success")
        self.assertEqual(payload["verification"]["requested_song_id"], "33894312")
        self.assertEqual(payload["verification"]["song_id"], "185668")
        self.assertTrue(payload["verification"]["quality_satisfied"])
        self.assertTrue(payload["verification"]["fallback_scan"]["found_usable_candidate"])
        self.assertTrue(payload["verification"]["download"]["success"])
        self.assertEqual(download_calls[0][0], 185668)
        self.assertIn("MUSIC_U=browser_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertNotIn("browser_music_u", text)
        self.assertNotIn("browser_csrf", text)

    def test_browser_cookie_login_rolls_back_unconfirmed_cookie(self):
        self.cookie_path.write_text("MUSIC_U=existing_music_u; __csrf=existing_csrf", encoding="utf-8")
        with patch("main.browser_cookie_login", return_value={
            "success": True,
            "method": "browser_cookie",
            "cookie_count": 2,
            "has_music_u": True,
            "cookies": {
                "MUSIC_U": "expired_browser_music_u",
                "__csrf": "expired_browser_csrf",
            },
        }), patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")):
            response = self.client.post("/api/member-cookie/browser-login", json={"timeout": 20})

        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "BROWSER_COOKIE_ACCOUNT_UNCONFIRMED")
        self.assertTrue(payload["data"]["restored_previous_cookie"])
        self.assertIn("MUSIC_U=existing_music_u", self.cookie_path.read_text(encoding="utf-8"))
        text = response.get_data(as_text=True)
        self.assertNotIn("expired_browser_music_u", text)
        self.assertNotIn("existing_music_u", text)

    def test_browser_cookie_login_reports_missing_music_u_without_writing(self):
        with patch("main.browser_cookie_login", return_value={
            "success": True,
            "method": "browser_cookie",
            "cookie_count": 1,
            "has_music_u": False,
            "cookies": {"__csrf": "browser_csrf"},
        }):
            response = self.client.post("/api/member-cookie/browser-login", json={"timeout": 20})

        self.assertEqual(response.status_code, 409)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "BROWSER_COOKIE_MISSING")
        self.assertFalse(self.cookie_path.exists())
        self.assertNotIn("browser_csrf", response.get_data(as_text=True))

    def test_browser_cookie_login_timeout_is_reported(self):
        with patch("main.browser_cookie_login", return_value={
            "success": False,
            "method": "browser_cookie",
            "stage": "wait_cookie",
            "cookie_count": 0,
            "has_music_u": False,
            "error": "login timeout",
        }):
            response = self.client.post("/api/member-cookie/browser-login", json={"timeout": 20})

        self.assertEqual(response.status_code, 408)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "BROWSER_COOKIE_LOGIN_TIMEOUT")
        self.assertEqual(payload["data"]["login_status"], "failed")
        self.assertEqual(payload["data"]["browser_login"]["failure_reason"], "temporary_browser_login_timeout")
        self.assertTrue(payload["data"]["browser_login"]["next_steps"])
        self.assertFalse(self.cookie_path.exists())

    def test_browser_cookie_login_reports_missing_browser_with_next_steps(self):
        with patch("main.browser_cookie_login", return_value={
            "success": False,
            "method": "browser_cookie",
            "stage": "browser",
            "error": "未找到 Chrome/Edge",
        }):
            response = self.client.post("/api/member-cookie/browser-login", json={"timeout": 20})

        self.assertEqual(response.status_code, 500)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "BROWSER_EXECUTABLE_NOT_FOUND")
        self.assertEqual(payload["data"]["login_status"], "failed")
        self.assertEqual(payload["data"]["browser_login"]["failure_reason"], "browser_not_found")
        self.assertTrue(payload["data"]["browser_login"]["next_steps"])
        self.assertFalse(self.cookie_path.exists())

    def test_network_diagnostics_requires_real_https_probe(self):
        with patch.object(main.api_service, "_probe_tcp", return_value={
            "host": "unit",
            "port": 443,
            "reachable": True,
            "latency_ms": 1,
            "error": "",
        }), patch.object(main.api_service, "_probe_https", side_effect=[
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
        ]), patch.object(main.api_service, "_probe_https_post", side_effect=[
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
            response = self.client.get("/api/network-diagnostics")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertFalse(payload["reachable"])
        self.assertTrue(payload["network_blocked"])
        self.assertEqual(len(payload["http_probes"]), 2)
        self.assertEqual(len(payload["post_probes"]), 2)

    def test_qr_key_failure_keeps_both_provider_errors(self):
        manager = QRLoginManager()
        with patch.object(manager, "_generate_qr_key_eapi", side_effect=APIException("eapi blocked")), \
                patch.object(manager, "_generate_qr_key_weapi", side_effect=music_api.requests.RequestException("weapi blocked")):
            with self.assertRaises(APIException) as context:
                manager.generate_qr_key()

        message = str(context.exception)
        self.assertIn("eapi: eapi blocked", message)
        self.assertIn("weapi: request failed: weapi blocked", message)

    def test_member_verify_requires_music_u(self):
        self.cookie_path.unlink(missing_ok=True)
        response = self.client.post("/api/member-cookie/verify", json={"song_id": "185668", "level": "lossless"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")

    def test_parse_self_check_rejects_member_quality_without_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("tools.parse_self_check.name_v1") as name_mock, patch("tools.parse_self_check.url_v1") as url_mock:
            result = parse_self_check.check_parse(185668, "lossless")

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MEMBER_COOKIE_MISSING")
        self.assertFalse(result["cookie_used"]["usable_for_member"])
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_health_marks_placeholder_cookie_not_ready(self):
        self.cookie_path.write_text("MUSIC_U=mock_music_u; __csrf=mock_csrf", encoding="utf-8")

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["cookie_status"], "invalid")
        self.assertFalse(payload["ready_for_parse"])
        self.assertTrue(payload["placeholder_cookie"])

    def test_member_verify_rejects_placeholder_cookie(self):
        self.cookie_path.write_text("MUSIC_U=mock_music_u; __csrf=mock_csrf", encoding="utf-8")

        response = self.client.post("/api/member-cookie/verify", json={"song_id": "185668", "level": "lossless"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_PLACEHOLDER")

    def test_member_verify_default_probe_blocks_unconfirmed_cookie_before_parse_without_leaking_values(self):
        self.cookie_path.write_text("MUSIC_U=expired_music_u; __csrf=expired_csrf", encoding="utf-8")
        with patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")), \
                patch("main.name_v1") as name_mock, patch("main.url_v1") as url_mock:
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "lossless",
            })

        self.assertEqual(response.status_code, 401)
        text = response.get_data(as_text=True)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
        self.assertFalse(payload["data"]["account_probe"]["logged_in"])
        self.assertFalse(payload["data"]["resolved"])
        self.assertNotIn("expired_music_u", text)
        self.assertNotIn("expired_csrf", text)
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_member_cookie_preflight_accepts_request_cookie_without_saving(self):
        self.cookie_path.unlink(missing_ok=True)

        response = self.client.post("/api/member-cookie/preflight", json={
            "cookie": "MUSIC_U=preflight_music_u; __csrf=preflight_csrf; NMTID=preflight_nmtid",
        })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        data = payload["data"]
        self.assertTrue(data["ready_for_member_parse"])
        self.assertFalse(data["will_persist"])
        self.assertEqual(data["missing_keys"], [])
        self.assertEqual(data["cookie"]["source"], "request")
        self.assertTrue(data["cookie"]["request_cookie_used"])
        self.assertTrue(data["cookie"]["has_music_u"])
        self.assertIn("MUSIC_U", data["cookie"]["present_keys"])
        self.assertFalse(self.cookie_path.exists())
        payload_text = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("preflight_music_u", payload_text)
        self.assertNotIn("preflight_csrf", payload_text)

    def test_member_cookie_preflight_rejects_placeholder_request_cookie(self):
        self.cookie_path.unlink(missing_ok=True)

        response = self.client.post("/api/member-cookie/probe", json={
            "cookie": "MUSIC_U=mock_music_u; __csrf=mock_csrf",
        })

        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "MEMBER_COOKIE_PLACEHOLDER")
        self.assertFalse(payload["data"]["ready_for_member_parse"])
        self.assertEqual(payload["data"]["cookie"]["source"], "request")

    def test_member_cookie_preflight_uses_current_file_cookie(self):
        self.cookie_path.write_text("MUSIC_U=file_music_u; __csrf=file_csrf", encoding="utf-8")

        response = self.client.get("/api/member-cookie/preflight")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["data"]["ready_for_member_parse"])
        self.assertEqual(payload["data"]["cookie"]["source"], "file")
        self.assertFalse(payload["data"]["cookie"]["request_cookie_used"])
        payload_text = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("file_music_u", payload_text)

    def test_manual_member_cookie_login_rejects_placeholder_cookie(self):
        config_path = main.api_service._member_config_path()
        original_config = config_path.read_text(encoding="utf-8") if config_path.exists() else None
        try:
            main.api_service._save_member_config({
                "account_name": "existing account",
                "membership_type": "vip",
                "remark": "keep me",
            })

            response = self.client.post("/api/member-cookie", json={
                "account_name": "unit account",
                "membership_type": "svip",
                "remark": "should not save",
                "cookie": "MUSIC_U=mock_music_u; __csrf=mock_csrf",
            })

            self.assertEqual(response.status_code, 400)
            payload = response.get_json()
            self.assertIn("测试占位", payload["message"])
            self.assertFalse(self.cookie_path.exists())
            saved = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["account_name"], "existing account")
            self.assertEqual(saved["membership_type"], "vip")
            self.assertEqual(saved["remark"], "keep me")
        finally:
            if original_config is None:
                config_path.unlink(missing_ok=True)
            else:
                config_path.write_text(original_config, encoding="utf-8")

    def test_manual_member_cookie_login_default_probe_confirms_account_without_leaking_cookie(self):
        with patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "manual user",
            "avatarUrl": "https://example.test/avatar.jpg",
            "vipType": 11,
            "raw": {"sensitive": "ignored"},
        }) as profile_mock:
            response = self.client.post("/api/member-cookie", json={
                "account_name": "unit account",
                "membership_type": "svip",
                "remark": "manual login",
                "cookie": "MUSIC_U=manual_music_u; __csrf=manual_csrf",
            })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertTrue(payload["cookie"]["ready_for_parse"])
        self.assertTrue(payload["account_probe"]["logged_in"])
        self.assertEqual(payload["account_probe"]["profile"]["nickname"], "manual user")
        self.assertNotIn("raw", payload["account_probe"]["profile"])
        self.assertIn("MUSIC_U=manual_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertNotIn("manual_music_u", text)
        self.assertNotIn("manual_csrf", text)
        profile_mock.assert_called_once()

    def test_manual_member_cookie_login_accepts_copied_cookie_header_line(self):
        with patch("main.account_profile", return_value={
            "userId": 123,
            "nickname": "header user",
            "avatarUrl": "https://example.test/avatar.jpg",
            "vipType": 11,
        }):
            response = self.client.post("/api/member-cookie", json={
                "cookie": "Cookie: MUSIC_U=header_music_u; __csrf=header_csrf; NMTID=header_nmtid",
            })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        saved_cookie = self.cookie_path.read_text(encoding="utf-8")
        self.assertIn("MUSIC_U=header_music_u", saved_cookie)
        self.assertIn("__csrf=header_csrf", saved_cookie)
        self.assertNotIn("header_music_u", text)
        self.assertNotIn("header_csrf", text)

    def test_manual_member_cookie_login_can_verify_parse_after_saving(self):
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                33894312: {"id": 33894312, "url": "https://example.test/primary.mp3", "level": "exhigh", "type": "mp3", "size": 4},
                185668: {"id": 185668, "url": "https://example.test/candidate.flac", "level": "lossless", "type": "flac", "size": 8},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "candidate.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.account_profile", return_value={"userId": 123, "nickname": "manual user"}), \
                    patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/member-cookie", json={
                    "cookie": "MUSIC_U=manual_music_u; __csrf=manual_csrf",
                    "verify_parse": True,
                    "song_id": "33894312",
                    "level": "lossless",
                    "fallback_song_ids": "185668",
                    "download": True,
                })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        payload = response.get_json()["data"]
        self.assertEqual(payload["verification_status"], "success")
        self.assertEqual(payload["verification"]["requested_song_id"], "33894312")
        self.assertEqual(payload["verification"]["song_id"], "185668")
        self.assertTrue(payload["verification"]["quality_satisfied"])
        self.assertEqual(download_calls[0][0], 185668)
        self.assertIn("MUSIC_U=manual_music_u", self.cookie_path.read_text(encoding="utf-8"))
        self.assertNotIn("manual_music_u", text)
        self.assertNotIn("manual_csrf", text)

    def test_manual_member_cookie_login_rolls_back_unconfirmed_cookie(self):
        self.cookie_path.write_text("MUSIC_U=existing_music_u; __csrf=existing_csrf", encoding="utf-8")
        config_path = main.api_service._member_config_path()
        original_config = config_path.read_text(encoding="utf-8") if config_path.exists() else None
        try:
            main.api_service._save_member_config({
                "account_name": "existing account",
                "membership_type": "vip",
                "remark": "keep me",
            })

            with patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")):
                response = self.client.post("/api/member-cookie", json={
                    "account_name": "new account",
                    "membership_type": "svip",
                    "remark": "should roll back",
                    "cookie": "MUSIC_U=expired_music_u; __csrf=expired_csrf",
                })

            self.assertEqual(response.status_code, 401)
            payload = response.get_json()
            self.assertEqual(payload["error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
            self.assertTrue(payload["data"]["restored_previous_cookie"])
            self.assertIn("MUSIC_U=existing_music_u", self.cookie_path.read_text(encoding="utf-8"))
            saved = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["account_name"], "existing account")
            self.assertEqual(saved["membership_type"], "vip")
            self.assertEqual(saved["remark"], "keep me")
            text = response.get_data(as_text=True)
            self.assertNotIn("expired_music_u", text)
            self.assertNotIn("existing_music_u", text)
        finally:
            if original_config is None:
                config_path.unlink(missing_ok=True)
            else:
                config_path.write_text(original_config, encoding="utf-8")

    def test_download_high_quality_rejects_placeholder_cookie(self):
        self.cookie_path.write_text("MUSIC_U=mock_music_u; __csrf=mock_csrf", encoding="utf-8")

        response = self.client.post("/download", json={"id": "185668", "quality": "lossless", "format": "json"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_PLACEHOLDER")

    def test_member_cookie_delete_clears_cookie_but_keeps_config(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        config_path = main.api_service._member_config_path()
        original_config = config_path.read_text(encoding="utf-8") if config_path.exists() else None
        try:
            main.api_service._save_member_config({
                "account_name": "unit account",
                "membership_type": "vip",
                "remark": "keep me",
            })

            response = self.client.delete("/api/member-cookie")

            self.assertEqual(response.status_code, 200)
            payload = response.get_json()["data"]
            self.assertFalse(self.cookie_path.exists())
            self.assertFalse(payload["cookie"]["ready_for_parse"])
            self.assertEqual(payload["account_name"], "unit account")
            self.assertTrue(payload["cleared"]["cleared"])
        finally:
            if original_config is None:
                config_path.unlink(missing_ok=True)
            else:
                config_path.write_text(original_config, encoding="utf-8")

    def test_member_verify_reports_resolved_song_url(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album"},
            }],
        }) as name_mock, patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "type": "mp3", "size": 1024, "br": 128000}],
        }) as url_mock:
            response = self.client.post("/api/member-cookie/verify", json={"song_id": "185668", "level": "standard"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["resolved"])
        self.assertEqual(payload["song"]["name"], "unit song")
        self.assertEqual(payload["api_level"], "standard")
        self.assertTrue(payload["quality_satisfied"])
        self.assertFalse(payload["quality_downgraded"])
        name_mock.assert_called_once()
        url_mock.assert_called_once()

    def test_member_verify_reports_quality_downgrade(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "unit song", "ar": [], "al": {}}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "exhigh", "type": "mp3", "size": 1024, "br": 320000}],
        }):
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "lossless",
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["resolved"])
        self.assertEqual(payload["api_level"], "exhigh")
        self.assertFalse(payload["quality_satisfied"])
        self.assertTrue(payload["quality_downgraded"])
        self.assertIn("lossless", payload["quality_warning"])

    def test_member_verify_can_download_when_requested(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        expected_info = {}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "verify.mp3"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                expected_info["music_id"] = music_id
                expected_info["quality"] = quality
                expected_info["music_info"] = music_info
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                    "dt": 240000,
                    "no": 1,
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "type": "mp3", "size": 4}],
            }), patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/member-cookie/verify", json={
                    "song_id": "185668",
                    "level": "standard",
                    "download": True,
                })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["download"]["success"])
        self.assertEqual(payload["download"]["file_path"], str(fake_path.absolute()))
        self.assertEqual(expected_info["music_id"], 185668)
        self.assertEqual(expected_info["quality"], "standard")
        self.assertIsInstance(expected_info["music_info"], MusicInfo)
        self.assertEqual(expected_info["music_info"].download_url, "https://example.test/song.mp3")

    def test_member_acceptance_passes_when_login_quality_and_download_are_proven(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "verify.flac"
            fake_path.write_bytes(b"mock")

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                    "dt": 240000,
                    "no": 1,
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 4}],
            }), patch.object(main.api_service.downloader, "download_music_file", return_value=DownloadResult(
                success=True,
                file_path=str(fake_path),
                file_size=4,
            )), patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}):
                response = self.client.post("/api/member-cookie/acceptance", json={
                    "song_id": "185668",
                    "quality": "SQ",
                })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertTrue(data["summary"]["current_session_complete"])
        self.assertTrue(data["summary"]["complete"])
        self.assertFalse(data["summary"]["release_complete"])
        self.assertTrue(data["summary"]["login_proven"])
        self.assertTrue(data["summary"]["high_quality_proven"])
        self.assertTrue(data["summary"]["download_proven"])
        self.assertTrue(data["diagnostics"]["account_logged_in"])
        self.assertEqual(data["account_probe"]["profile"]["nickname"], "unit user")
        self.assertEqual(data["verification"]["download"]["file_path"], str(fake_path.absolute()))
        report_path = Path(data["report"]["file_path"])
        self.assertTrue(report_path.exists())
        self.assertTrue(report_path.name.startswith("v3_"))
        self.assertTrue(report_path.name.endswith("_current_account_acceptance_report.json"))

    def test_member_acceptance_reports_quality_downgrade_blocker(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "unit song", "ar": [], "al": {}}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "exhigh", "type": "mp3", "size": 4}],
        }), patch.object(main.api_service.downloader, "download_music_file") as download_mock, \
                patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}):
            response = self.client.post("/api/member-cookie/acceptance", json={
                "song_id": "185668",
                "level": "lossless",
            })

        self.assertEqual(response.status_code, 200)
        summary = response.get_json()["data"]["summary"]
        data = response.get_json()["data"]
        self.assertFalse(summary["current_session_complete"])
        self.assertFalse(summary["complete"])
        self.assertFalse(summary["release_complete"])
        self.assertTrue(summary["login_proven"])
        self.assertTrue(summary["parse_proven"])
        self.assertFalse(summary["high_quality_proven"])
        self.assertFalse(summary["download_proven"])
        self.assertTrue(any("目标会员音质" in item for item in summary["blockers"]))
        self.assertEqual(data["diagnostics"]["song_id"], "185668")
        self.assertTrue(any("v2_20260622_lossless_candidate_scan.py" in item for item in data["next_actions"]))
        self.assertTrue(any("--level lossless" in item for item in data["next_actions"]))
        download_mock.assert_not_called()

    def test_member_acceptance_uses_fallback_candidate_and_scrubs_report_url(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                33894312: {"id": 33894312, "url": "https://example.test/primary.mp3", "level": "exhigh", "type": "mp3", "size": 4},
                185668: {"id": 185668, "url": "https://example.test/candidate.flac", "level": "lossless", "type": "flac", "size": 8},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "candidate.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download), \
                    patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}):
                response = self.client.post("/api/member-cookie/acceptance", json={
                    "song_id": "33894312",
                    "level": "lossless",
                    "fallback_song_ids": "185668",
                })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertTrue(data["summary"]["current_session_complete"])
        self.assertTrue(data["summary"]["high_quality_proven"])
        self.assertEqual(data["verification"]["requested_song_id"], "33894312")
        self.assertEqual(data["verification"]["song_id"], "185668")
        self.assertEqual(data["diagnostics"]["song_id"], "185668")
        self.assertEqual(download_calls[0][0], 185668)
        report_text = Path(data["report"]["file_path"]).read_text(encoding="utf-8")
        self.assertNotIn("https://example.test/primary.mp3", report_text)
        self.assertNotIn("https://example.test/candidate.flac", report_text)
        self.assertIn('"url_present": true', report_text)

    def test_member_acceptance_rejects_unconfirmed_cookie_without_leaking_values(self):
        self.cookie_path.write_text("MUSIC_U=expired_music_u; __csrf=expired_csrf", encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "verify.flac"
            fake_path.write_bytes(b"mock")

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album"},
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 4}],
            }), patch.object(main.api_service.downloader, "download_music_file", return_value=DownloadResult(
                success=True,
                file_path=str(fake_path),
                file_size=4,
            )), patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")):
                response = self.client.post("/api/member-cookie/acceptance", json={
                    "song_id": "185668",
                    "level": "lossless",
                })

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        data = response.get_json()["data"]
        self.assertFalse(data["summary"]["current_session_complete"])
        self.assertFalse(data["summary"]["login_proven"])
        self.assertTrue(data["summary"]["parse_proven"])
        self.assertFalse(data["summary"]["high_quality_proven"])
        self.assertFalse(data["diagnostics"]["account_logged_in"])
        self.assertEqual(data["diagnostics"]["account_probe_error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
        self.assertTrue(any("临时浏览器" in action for action in data["next_actions"]))
        self.assertNotIn("expired_music_u", text)
        self.assertNotIn("expired_csrf", text)

    def test_member_acceptance_writes_report_when_cookie_is_missing(self):
        response = self.client.post("/api/member-cookie/acceptance", json={
            "song_id": "185668",
            "level": "lossless",
        })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertFalse(data["summary"]["current_session_complete"])
        self.assertFalse(data["diagnostics"]["cookie_has_music_u"])
        self.assertEqual(data["diagnostics"]["requested_level"], "lossless")
        self.assertEqual(data["verification"]["song_id"], "185668")
        self.assertIn("MUSIC_U", data["next_actions"][0])
        self.assertIn("临时浏览器", data["next_actions"][0])
        report_path = Path(data["report"]["file_path"])
        self.assertTrue(report_path.exists())
        self.assertIn("current_account_acceptance_report", report_path.name)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertFalse(report["diagnostics"]["cookie_has_music_u"])
        self.assertEqual(report["diagnostics"]["requested_level"], "lossless")
        self.assertIn("MUSIC_U", report["next_actions"][0])
        self.assertIn("临时浏览器", report["next_actions"][0])

    def test_member_verify_download_skips_when_url_empty(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "restricted", "ar": [], "al": {}}],
            "privileges": [{"playMaxBrLevel": "exhigh", "downloadMaxBrLevel": "exhigh"}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "", "level": "lossless", "size": 0}],
        }), patch.object(main.api_service.downloader, "download_music_file") as download_mock:
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "lossless",
                "download": True,
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertFalse(payload["resolved"])
        self.assertIn("exhigh", payload["failure_summary"])
        self.assertEqual(payload["diagnostics"]["privilege"]["playMaxBrLevel"], "exhigh")
        self.assertTrue(payload["download"]["skipped"])
        download_mock.assert_not_called()

    def test_member_verify_defaults_to_stable_parse_song(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 33894312, "name": "default song", "ar": [], "al": {}}],
        }) as name_mock, patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 33894312, "url": "https://example.test/default.flac", "level": "lossless"}],
        }) as url_mock:
            response = self.client.post("/api/member-cookie/verify", json={"probe_account": False})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["song_id"], "33894312")
        name_mock.assert_called_once_with(33894312, {"MUSIC_U": "unit_music_u"})
        url_mock.assert_called_once_with(33894312, "lossless", {"MUSIC_U": "unit_music_u"})

    def test_member_verify_accepts_quality_field_alias(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "unit song", "ar": [], "al": {}}],
        }) as name_mock, patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless"}],
        }) as url_mock:
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "quality": "SQ",
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["level"], "lossless")
        self.assertTrue(payload["quality_satisfied"])
        name_mock.assert_called_once_with(185668, {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

    def test_member_verify_download_skips_when_quality_downgraded(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "unit song", "ar": [], "al": {}}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "exhigh", "type": "mp3", "size": 1024}],
        }), patch.object(main.api_service.downloader, "download_music_file") as download_mock:
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "lossless",
                "download": True,
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertTrue(payload["resolved"])
        self.assertFalse(payload["quality_satisfied"])
        self.assertTrue(payload["quality_downgraded"])
        self.assertTrue(payload["download"]["skipped"])
        self.assertIn("lower than requested lossless", payload["download"]["reason"])
        download_mock.assert_not_called()

    def test_member_verify_downloads_fallback_candidate_when_primary_is_downgraded(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                33894312: {"id": 33894312, "url": "https://example.test/primary.mp3", "level": "exhigh", "type": "mp3", "size": 4},
                185668: {"id": 185668, "url": "https://example.test/candidate.flac", "level": "lossless", "type": "flac", "size": 8},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "candidate.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/member-cookie/verify", json={
                    "song_id": "33894312",
                    "level": "lossless",
                    "fallback_song_ids": "185668",
                    "download": True,
                    "probe_account": False,
                })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["requested_song_id"], "33894312")
        self.assertEqual(payload["song_id"], "185668")
        self.assertTrue(payload["quality_satisfied"])
        self.assertEqual(payload["api_level"], "lossless")
        self.assertTrue(payload["fallback_scan"]["found_usable_candidate"])
        self.assertEqual(payload["fallback_scan"]["selected_song_id"], "185668")
        self.assertEqual(payload["primary_parse"]["song_id"], "33894312")
        self.assertTrue(payload["download"]["success"])
        self.assertEqual(download_calls[0][0], 185668)
        self.assertEqual(download_calls[0][2].download_url, "https://example.test/candidate.flac")

    def test_member_verify_reports_network_blocked(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u", encoding="utf-8")
        with patch("main.name_v1", side_effect=APIException("WinError 10013 socket blocked")):
            response = self.client.post("/api/member-cookie/verify", json={"song_id": "185668", "level": "standard"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error_code"], "EXTERNAL_NETWORK_BLOCKED")

    def test_member_candidate_scan_summarizes_quality_results(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "artist"}],
                    "al": {"name": "album"},
                }],
                "privileges": [{"playMaxBrLevel": "lossless", "downloadMaxBrLevel": "lossless"}],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                1: {"url": "https://example.test/1.flac", "level": "lossless", "type": "flac", "size": 10},
                2: {"url": "https://example.test/2.mp3", "level": "exhigh", "type": "mp3", "size": 8},
                3: {"url": "", "level": None, "code": 404, "size": 0},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}), \
                patch("main.name_v1", side_effect=fake_name), patch("main.url_v1", side_effect=fake_url):
            response = self.client.post("/api/member-cookie/scan-candidates", json={
                "song_ids": "1,2,3,2",
                "quality": "SQ",
            })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertEqual(data["summary"]["total"], 3)
        self.assertEqual(data["summary"]["satisfied_count"], 1)
        self.assertEqual(data["summary"]["downgraded_count"], 1)
        self.assertEqual(data["summary"]["unresolved_count"], 1)
        self.assertEqual(data["summary"]["satisfied_song_ids"], ["1"])
        self.assertEqual([item["status"] for item in data["results"]], ["satisfied", "downgraded", "unresolved"])
        self.assertTrue(data["account_probe"]["logged_in"])

    def test_member_candidate_scan_blocks_unconfirmed_cookie_before_api(self):
        self.cookie_path.write_text("MUSIC_U=expired_music_u; __csrf=expired_csrf", encoding="utf-8")
        with patch("main.account_profile", side_effect=APIException("当前 Cookie 未返回网易云账号资料")), \
                patch("main.name_v1") as name_mock, patch("main.url_v1") as url_mock:
            response = self.client.post("/api/member-cookie/scan-candidates", json={
                "song_ids": "1,2,3",
                "level": "lossless",
            })

        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
        self.assertFalse(payload["data"]["account_probe"]["logged_in"])
        self.assertEqual(payload["data"]["summary"]["total"], 0)
        self.assertEqual(payload["data"]["results"], [])
        name_mock.assert_not_called()
        url_mock.assert_not_called()
        text = response.get_data(as_text=True)
        self.assertNotIn("expired_music_u", text)
        self.assertNotIn("expired_csrf", text)

    def test_member_candidate_scan_requires_music_u(self):
        self.cookie_path.unlink(missing_ok=True)
        response = self.client.post("/api/member-cookie/scan-candidates", json={"song_ids": "1", "level": "lossless"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")

    def test_member_candidate_scan_limits_batch_size(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u", encoding="utf-8")
        song_ids = ",".join(str(index) for index in range(1, 22))
        response = self.client.post("/api/member-cookie/scan-candidates", json={"song_ids": song_ids})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "TOO_MANY_SONG_IDS")

    def test_qr_success_honors_cookie_file_env(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "nested" / "cookie.txt"
            os.environ["COOKIE_FILE"] = str(cookie_file)
            with patch.object(main.QRLoginManager, "check_qr_login", return_value=(
                803,
                {"MUSIC_U": "env_music_u", "__csrf": "env_csrf"},
            )):
                response = self.client.post("/api/qr-login/status", json={
                    "qr_key": "mock-key",
                    "probe_account": False,
                })

            self.assertEqual(response.status_code, 200)
            self.assertIn("MUSIC_U=env_music_u", cookie_file.read_text(encoding="utf-8"))
            self.assertEqual(response.get_json()["data"]["member"]["cookie"]["cookie_file"], str(cookie_file.absolute()))

    def test_song_json_uses_normalized_id_and_cookie(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
            }],
        }) as name_mock, patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "standard", "size": 1024, "type": "flac"}],
        }) as url_mock, patch("main.lyric_v1", return_value={"lrc": {"lyric": "lyric"}, "tlyric": {"lyric": ""}}):
            response = self.client.post("/song", json={
                "url": "https://music.163.com/#/song?id=185668",
                "level": "standard",
                "type": "json",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["result"], payload["data"])
        self.assertEqual(payload["data"]["id"], "185668")
        self.assertEqual(payload["data"]["name"], "unit song")
        self.assertEqual(payload["data"]["pic"], "https://example.test/pic.jpg")
        self.assertEqual(payload["data"]["picUrl"], "https://example.test/pic.jpg")
        self.assertEqual(payload["data"]["coverImgUrl"], "https://example.test/pic.jpg")
        self.assertEqual(payload["data"]["pic_url"], "https://example.test/pic.jpg")
        name_mock.assert_called_once_with(185668, {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})
        self.assertEqual(url_mock.call_args.args[0], 185668)
        self.assertEqual(url_mock.call_args.args[2]["MUSIC_U"], "unit_music_u")

    def test_song_json_returns_basic_info_when_url_and_lyric_fail(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
            }],
        }), patch("main.url_v1", side_effect=APIException("URL unavailable")), patch("main.lyric_v1", side_effect=APIException("lyric unavailable")):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "json",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["name"], "unit song")
        self.assertEqual(payload["url"], "")
        self.assertIn("URL unavailable", payload["url_error"])
        self.assertIn("lyric unavailable", payload["lyric_error"])

    def test_song_url_rejects_empty_url_from_netease(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "restricted"}],
            "privileges": [{"st": -200, "pl": 0, "dl": 0, "toast": True}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "", "level": "lossless", "code": 404}],
        }):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "url",
            })

        self.assertEqual(response.status_code, 404)
        payload = response.get_json()
        self.assertIn("获取音乐URL失败", payload["message"])
        self.assertEqual(payload["diagnostics"]["url_code"], 404)
        self.assertEqual(payload["diagnostics"]["privilege"]["st"], -200)
        self.assertIn("failure_summary", payload)

    def test_song_type_url_returns_url_and_size_without_quality_gate(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{
                "id": 185668,
                "url": "https://example.test/song.mp3",
                "level": "exhigh",
                "size": 1024,
                "type": "mp3",
            }],
        }):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "url",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["url"], "https://example.test/song.mp3")
        self.assertEqual(payload["api_level"], "exhigh")
        self.assertEqual(payload["size"], 1024)
        self.assertEqual(payload["size_formatted"], "1.00KB")
        self.assertTrue(payload["quality_satisfied"])
        self.assertFalse(payload["quality_downgraded"])

    def test_song_url_requires_member_cookie_for_member_quality(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "", "level": "lossless"}],
        }) as url_mock:
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "url",
            })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")
        url_mock.assert_not_called()

    def test_song_type_url_accepts_quality_field_for_standard_parse_without_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
        }) as url_mock:
            response = self.client.post("/song", json={
                "id": "185668",
                "quality": "standard",
                "type": "url",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["requested_level"], "standard")
        self.assertTrue(payload["quality_satisfied"])
        url_mock.assert_called_once_with(185668, "standard", {})

    def test_song_json_requires_member_cookie_for_member_quality(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.name_v1") as name_mock, patch("main.url_v1") as url_mock:
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "json",
            })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_song_url_rejects_placeholder_cookie_for_member_quality(self):
        self.cookie_path.write_text("MUSIC_U=mock_music_u; __csrf=mock_csrf", encoding="utf-8")
        with patch("main.url_v1") as url_mock:
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "url",
            })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_PLACEHOLDER")
        url_mock.assert_not_called()

    def test_song_json_uses_request_cookie_without_file_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "request cookie song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
            }],
        }) as name_mock, patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "size": 1024, "type": "flac"}],
        }) as url_mock, patch("main.lyric_v1", return_value={"lrc": {"lyric": ""}, "tlyric": {"lyric": ""}}):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "json",
                "cookie": "MUSIC_U=request_music_u; __csrf=request_csrf",
            })

        self.assertEqual(response.status_code, 200)
        payload_text = json.dumps(response.get_json(), ensure_ascii=False)
        self.assertNotIn("request_music_u", payload_text)
        name_mock.assert_called_once_with(185668, {"MUSIC_U": "request_music_u", "__csrf": "request_csrf"})
        self.assertEqual(url_mock.call_args.args[2]["MUSIC_U"], "request_music_u")

    def test_song_json_returns_url_and_size_without_quality_gate(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "downgraded song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
            }],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{
                "id": 185668,
                "url": "https://example.test/song.mp3",
                "level": "exhigh",
                "size": 1024,
                "type": "mp3",
            }],
        }), patch("main.lyric_v1", return_value={"lrc": {"lyric": ""}, "tlyric": {"lyric": ""}}):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "lossless",
                "type": "json",
            })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertEqual(data["name"], "downgraded song")
        self.assertEqual(data["url"], "https://example.test/song.mp3")
        self.assertEqual(data["size"], "1.00KB")
        self.assertEqual(data["api_level"], "exhigh")
        self.assertTrue(data["quality_satisfied"])
        self.assertFalse(data["quality_downgraded"])

    def test_song_url_v1_uses_request_cookie_header_without_file_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "size": 1024, "type": "flac"}],
        }) as url_mock:
            response = self.client.post(
                "/song/url/v1",
                json={"id": "185668", "level": "lossless"},
                headers={"X-Netease-Cookie": "MUSIC_U=header_music_u; __csrf=header_csrf"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(url_mock.call_args.args[2]["MUSIC_U"], "header_music_u")
        self.assertEqual(url_mock.call_args.args[2]["__csrf"], "header_csrf")

    def test_song_url_v1_accepts_quality_field_for_standard_parse_without_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
        }) as url_mock:
            response = self.client.post("/song/url/v1", json={
                "id": "185668",
                "quality": "standard",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["requested_level"], "standard")
        self.assertTrue(payload["quality_satisfied"])
        url_mock.assert_called_once_with(185668, "standard", {})

    def test_song_url_v1_returns_downgraded_url_and_size_for_single_song(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{
                "id": 185668,
                "url": "https://example.test/song.mp3",
                "level": "exhigh",
                "size": 1024,
                "type": "mp3",
            }],
        }):
            response = self.client.post("/song/url/v1", json={"id": "185668", "level": "lossless"})

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertTrue(data["quality_satisfied"])
        self.assertFalse(data["quality_downgraded"])
        self.assertEqual(data["api_level"], "exhigh")
        self.assertEqual(data["url"], "https://example.test/song.mp3")
        self.assertEqual(data["size"], 1024)
        self.assertEqual(data["size_formatted"], "1.00KB")

    def test_song_endpoint_accepts_hi_res_alias(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{
                "id": 185668,
                "url": "https://example.test/song.flac",
                "level": "hires",
                "size": 1024,
                "type": "flac",
            }],
        }) as url_mock:
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "Hi-Res",
                "type": "url",
            })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["requested_level"], "hires")
        url_mock.assert_called_once_with(185668, "hires", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

    def test_member_verify_request_cookie_status_is_masked(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "verified song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": ""},
            }],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "size": 1024, "type": "flac"}],
        }):
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "lossless",
                "cookie": "MUSIC_U=verify_music_u; __csrf=verify_csrf",
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["cookie"]["source"], "request")
        self.assertTrue(payload["data"]["cookie"]["request_cookie_used"])
        self.assertTrue(payload["data"]["cookie"]["has_music_u"])
        payload_text = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("verify_music_u", payload_text)
        self.assertNotIn("verify_csrf", payload_text)

    def test_member_cookie_status_exposes_consistent_usable_flag_without_leaking_values(self):
        self.cookie_path.write_text("MUSIC_U=status_music_u; __csrf=status_csrf", encoding="utf-8")

        response = self.client.get("/api/member-cookie")

        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        cookie = response.get_json()["data"]["cookie"]
        self.assertTrue(cookie["ready_for_parse"])
        self.assertTrue(cookie["usable_for_member"])
        self.assertNotIn("status_music_u", text)
        self.assertNotIn("status_csrf", text)

    def test_member_verify_accepts_common_quality_alias(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "alias song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": ""},
            }],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "size": 1024, "type": "flac"}],
        }) as url_mock:
            response = self.client.post("/api/member-cookie/verify", json={
                "song_id": "185668",
                "level": "SQ",
                "probe_account": False,
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["level"], "lossless")
        self.assertTrue(payload["quality_satisfied"])
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

    def test_request_placeholder_cookie_is_rejected_for_member_quality(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1") as url_mock:
            response = self.client.post("/song/url/v1", json={
                "id": "185668",
                "level": "lossless",
                "cookie": "MUSIC_U=mock_music_u; __csrf=mock_csrf",
            })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_PLACEHOLDER")
        url_mock.assert_not_called()

    def test_song_json_handles_missing_artist_and_album_fields(self):
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{"id": 185668, "name": "missing fields song"}],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "", "level": "standard", "size": 0}],
        }), patch("main.lyric_v1", return_value={}):
            response = self.client.post("/song", json={
                "id": "185668",
                "level": "standard",
                "type": "json",
            })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["name"], "missing fields song")
        self.assertEqual(payload["ar_name"], "")
        self.assertEqual(payload["al_name"], "")
        self.assertIn("url_error", payload)
        self.assertIn("url_failure_summary", payload)

    def test_invalid_song_id_is_rejected_before_external_api(self):
        with patch("main.name_v1") as name_mock:
            response = self.client.post("/song", json={"id": "not-a-song", "type": "json"})

        self.assertEqual(response.status_code, 400)
        name_mock.assert_not_called()

    def test_song_api_exception_reports_network_blocked(self):
        with patch("main.name_v1", side_effect=APIException("WinError 10013 socket blocked")):
            response = self.client.post("/song", json={"id": "185668", "level": "standard", "type": "json"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error_code"], "EXTERNAL_NETWORK_BLOCKED")

    def test_network_diagnostics_reports_probe_results(self):
        with patch.object(main.api_service, "_probe_tcp", side_effect=[
            {"host": "music.163.com", "port": 443, "reachable": False, "latency_ms": 1, "error": "WinError 10013"},
            {"host": "interface3.music.163.com", "port": 443, "reachable": False, "latency_ms": 1, "error": "WinError 10013"},
            {"host": "m701.music.126.net", "port": 443, "reachable": False, "latency_ms": 1, "error": "WinError 10013"},
        ]):
            response = self.client.get("/api/network-diagnostics")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertFalse(payload["reachable"])
        self.assertTrue(payload["network_blocked"])
        self.assertEqual(payload["python_executable"], os.path.abspath(main.sys.executable))
        self.assertTrue(payload["firewall_helper"].endswith("tools\\allow-python-outbound.ps1"))
        self.assertTrue(payload["remediation_steps"])
        self.assertTrue(any("allow-python-outbound.ps1" in step for step in payload["remediation_steps"]))

    def test_search_returns_track_rows_shape(self):
        with patch("main.search_music", return_value=[{
            "id": 185668,
            "name": "unit song",
            "artists": "unit artist",
            "album": "unit album",
            "picUrl": "https://example.test/pic.jpg",
        }]) as search_mock:
            response = self.client.post("/search", json={"keyword": "unit song", "limit": 1})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["result"], payload["data"])
        song = payload["data"][0]
        self.assertEqual(song["artist_string"], "unit artist")
        self.assertEqual(song["picUrl"], "https://example.test/pic.jpg")
        search_mock.assert_called_once()

    def test_search_rejects_non_positive_limit_before_external_api(self):
        with patch("main.search_music") as search_mock:
            response = self.client.post("/search", json={"keyword": "test", "limit": 0})

        self.assertEqual(response.status_code, 400)
        search_mock.assert_not_called()

    def test_search_caps_large_limit(self):
        with patch("main.search_music", return_value=[]) as search_mock:
            response = self.client.post("/search", json={"keyword": "test", "limit": 999})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(search_mock.call_args.args[2], 100)

    def test_playlist_accepts_hash_url_and_returns_tracks(self):
        with patch("main.playlist_detail", return_value={
            "id": 123,
            "name": "playlist",
            "coverImgUrl": "https://example.test/cover.jpg",
            "creator": "鐢ㄦ埛",
            "trackCount": 1,
            "tracks": [{"id": 185668, "name": "unit song", "artists": "unit artist", "album": "unit album", "picUrl": ""}],
        }) as playlist_mock:
            response = self.client.post("/playlist", json={"url": "https://music.163.com/#/playlist?id=123"})

        self.assertEqual(response.status_code, 200)
        response_payload = response.get_json()
        self.assertEqual(response_payload["code"], 200)
        self.assertEqual(response_payload["result"], response_payload["data"])
        payload = response_payload["data"]["playlist"]
        self.assertEqual(payload["tracks"][0]["id"], 185668)
        playlist_mock.assert_called_once()
        self.assertEqual(playlist_mock.call_args.args[0], 123)

    def test_album_accepts_hash_url_and_returns_songs(self):
        with patch("main.album_detail", return_value={
            "id": 456,
            "name": "album",
            "coverImgUrl": "https://example.test/cover.jpg",
            "artist": "unit artist",
            "songs": [{"id": 185668, "name": "unit song", "artists": "unit artist", "album": "unit album", "picUrl": ""}],
        }) as album_mock:
            response = self.client.post("/album", json={"url": "https://music.163.com/#/album?id=456"})

        self.assertEqual(response.status_code, 200)
        response_payload = response.get_json()
        self.assertEqual(response_payload["code"], 200)
        self.assertEqual(response_payload["result"], response_payload["data"])
        payload = response_payload["data"]["album"]
        self.assertEqual(payload["songs"][0]["name"], "unit song")
        album_mock.assert_called_once()
        self.assertEqual(album_mock.call_args.args[0], 456)

    def test_official_album_intro_scrapes_page_and_cover_color(self):
        from PIL import Image

        image = Image.new("RGB", (8, 8), (180, 42, 64))
        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")

        html_response = Mock()
        html_response.text = """
            <html><head>
                <meta property="og:title" content="unit album - 专辑 - 网易云音乐">
                <meta name="description" content="专辑简介：来自官网的专辑介绍">
                <meta property="og:image" content="https://p1.music.126.net/unit.jpg">
            </head><body>
                {"artist":{"name":"unit artist"},"publishTime":1710000000000,"size":12}
            </body></html>
        """
        html_response.raise_for_status = Mock()
        image_response = Mock()
        image_response.content = image_buffer.getvalue()
        image_response.raise_for_status = Mock()

        with patch("main.requests.get", side_effect=[html_response, image_response]) as get_mock:
            response = self.client.get("/api/album/official-intro?id=456")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]["album"]
        self.assertEqual(payload["id"], 456)
        self.assertEqual(payload["name"], "unit album")
        self.assertEqual(payload["description"], "来自官网的专辑介绍")
        self.assertEqual(payload["artist"], "unit artist")
        self.assertEqual(payload["trackCount"], 12)
        self.assertEqual(payload["source"], "music.163.com/album")
        self.assertEqual(payload["colorSource"], "cover")
        self.assertRegex(payload["mainColor"]["hex"], r"^#[0-9a-f]{6}$")
        self.assertEqual(len(get_mock.call_args_list), 2)

    def test_official_album_intro_prefers_escaped_page_payload_description(self):
        html_response = Mock()
        html_response.text = r"""
            <html><head>
                <meta property="og:title" content="json album - 专辑 - 网易云音乐">
                <meta name="description" content="专辑简介：泛用简介">
                <meta property="og:image" content="">
            </head><body>
                <script>
                    window.__NUXT__={"album":{"briefDesc":"第一行\\n第二行，包含\\u4e13\\u8f91脚本简介","picUrl":"https:\/\/p1.music.126.net\/json.jpg","artist":{"name":"json artist"},"size":9}};
                </script>
            </body></html>
        """
        html_response.raise_for_status = Mock()
        image_response = Mock()
        image_response.content = b"not an image"
        image_response.raise_for_status = Mock()

        with patch("main.requests.get", side_effect=[html_response, image_response]):
            response = self.client.get("/api/album/official-intro?id=456")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]["album"]
        self.assertEqual(payload["name"], "json album")
        self.assertEqual(payload["description"], "第一行\n第二行，包含专辑脚本简介")
        self.assertEqual(payload["coverImgUrl"], "https://p1.music.126.net/json.jpg")
        self.assertEqual(payload["artist"], "json artist")
        self.assertEqual(payload["trackCount"], 9)
        self.assertEqual(payload["colorSource"], "fallback")
        self.assertIn("封面主色提取失败", payload["warnings"][0])

    def test_official_album_intro_preserves_long_description_for_frontend_clamp(self):
        long_description = "首段介绍。" + "很长的专辑介绍" * 80 + "\\n第二段介绍。" + "连续字符" * 30
        html_response = Mock()
        html_response.text = f"""
            <html><head>
                <title>long album - 专辑 - 网易云音乐</title>
                <meta property="og:image" content="">
            </head><body>
                <script>{{"description":"{long_description}","picUrl":"https://p1.music.126.net/long.jpg","artistName":"long artist","trackCount":14}}</script>
            </body></html>
        """
        html_response.raise_for_status = Mock()
        image_response = Mock()
        image_response.content = b"not an image"
        image_response.raise_for_status = Mock()

        with patch("main.requests.get", side_effect=[html_response, image_response]):
            response = self.client.get("/api/album/official-intro?id=789")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]["album"]
        self.assertTrue(payload["description"].startswith("首段介绍。"))
        self.assertIn("\n第二段介绍。", payload["description"])
        self.assertGreater(len(payload["description"]), 300)
        self.assertEqual(payload["artist"], "long artist")
        self.assertEqual(payload["trackCount"], 14)

    def test_official_album_intro_reports_missing_description(self):
        html_response = Mock()
        html_response.text = """
            <html><head>
                <meta property="og:title" content="unit album - 专辑 - 网易云音乐">
                <meta property="og:image" content="https://p1.music.126.net/unit.jpg">
            </head></html>
        """
        html_response.raise_for_status = Mock()

        with patch("main.requests.get", return_value=html_response), \
             patch("main.album_detail", side_effect=APIException("fallback blocked")):
            response = self.client.get("/api/album/official-intro?id=456")

        self.assertEqual(response.status_code, 502)
        payload = response.get_json()
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error_code"], "ALBUM_OFFICIAL_INTRO_INCOMPLETE")
        self.assertIn("专辑简介", payload["message"])

    def test_official_album_intro_falls_back_to_album_detail_with_warning(self):
        from PIL import Image

        image = Image.new("RGB", (8, 8), (45, 92, 128))
        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")

        html_response = Mock()
        html_response.text = "<html><head><title>网易云音乐</title></head><body></body></html>"
        html_response.raise_for_status = Mock()
        image_response = Mock()
        image_response.content = image_buffer.getvalue()
        image_response.raise_for_status = Mock()

        with patch("main.requests.get", side_effect=[html_response, image_response]), \
             patch("main.album_detail", return_value={
                 "id": 456,
                 "name": "fallback album",
                 "coverImgUrl": "https://p1.music.126.net/fallback.jpg",
                 "artist": "fallback artist",
                 "publishTime": 1710000000000,
                 "description": "来自网易云专辑详情接口的简介",
                 "songs": [{"id": 1, "picUrl": "https://p1.music.126.net/song.jpg"}],
             }) as album_mock:
            response = self.client.get("/api/album/official-intro?id=456")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]["album"]
        self.assertEqual(payload["name"], "fallback album")
        self.assertEqual(payload["description"], "来自网易云专辑详情接口的简介")
        self.assertEqual(payload["artist"], "fallback artist")
        self.assertEqual(payload["trackCount"], 1)
        self.assertEqual(payload["source"], "music.163.com/api/v1/album fallback")
        self.assertEqual(payload["apiSourceUrl"], "https://music.163.com/api/v1/album/456")
        self.assertIn("官网专辑页缺少可解析字段", payload["warnings"][0])
        self.assertEqual(payload["colorSource"], "cover")
        album_mock.assert_called_once()

    def test_official_album_intro_fallback_passes_request_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        html_response = Mock()
        html_response.text = "<html><head><title>网易云音乐</title></head><body></body></html>"
        html_response.raise_for_status = Mock()
        image_response = Mock()
        image_response.content = b"not an image"
        image_response.raise_for_status = Mock()

        with patch("main.requests.get", side_effect=[html_response, image_response]), \
             patch("main.album_detail", return_value={
                 "id": 456,
                 "name": "fallback album",
                 "coverImgUrl": "https://p1.music.126.net/fallback.jpg",
                 "artist": "fallback artist",
                 "description": "fallback intro",
                 "songs": [],
             }) as album_mock:
            response = self.client.post("/api/album/official-intro", json={
                "id": "456",
                "cookie": "MUSIC_U=request_music_u; __csrf=request_csrf",
            })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(album_mock.call_args.args[1]["MUSIC_U"], "request_music_u")

    def test_official_album_intro_returns_offline_fallback_when_network_blocked(self):
        with patch("main.requests.get", side_effect=main.requests.ConnectionError("socket blocked")), \
             patch("main.album_detail", side_effect=APIException("detail blocked")):
            response = self.client.get("/api/album/official-intro?id=456")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["success"])
        album = payload["data"]["album"]
        self.assertEqual(album["source"], "offline fallback")
        self.assertEqual(album["colorSource"], "offline-fallback")
        self.assertTrue(album["coverImgUrl"].startswith("data:image/svg+xml"))
        self.assertIn("网易云官网专辑页读取失败", album["warnings"][0])

    def test_toplist_returns_official_lists(self):
        with patch("main.toplist_detail", return_value=[{
            "id": 3778678,
            "name": "toplist",
            "coverImgUrl": "https://example.test/top.jpg",
            "updateFrequency": "姣忓ぉ鏇存柊",
            "tracks": [{"first": "Song", "second": "Artist"}],
        }]) as toplist_mock:
            response = self.client.get("/toplist")

        self.assertEqual(response.status_code, 200)
        response_payload = response.get_json()
        self.assertEqual(response_payload["code"], 200)
        self.assertEqual(response_payload["result"], response_payload["data"])
        payload = response_payload["data"]["toplists"]
        self.assertEqual(payload[0]["id"], 3778678)
        self.assertEqual(payload[0]["tracks"][0]["first"], "Song")
        toplist_mock.assert_called_once()

    def test_nextmusic_song_info_returns_flat_target_site_shape(self):
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                "dt": 240000,
            }],
        }):
            response = self.client.post("/api/getSongInfo", json={"id": "185668"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["name"], "unit song")
        self.assertEqual(payload["data"]["singer"], "unit artist")
        self.assertEqual(payload["data"]["album"], "unit album")
        self.assertEqual(payload["data"]["picimg"], "https://example.test/pic.jpg")

    def test_nextmusic_song_lyric_returns_target_site_shape(self):
        with patch("main.lyric_v1", return_value={"lrc": {"lyric": "lyric"}, "tlyric": {"lyric": "translated"}}):
            response = self.client.post("/api/getSongLyric", json={"id": "185668"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["lrc"], "lyric")
        self.assertEqual(payload["data"]["tlyric"], "translated")

    def test_nextmusic_song_url_alias_returns_target_site_shape(self):
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
        }):
            response = self.client.post("/api/getSongUrl", json={"id": "185668", "level": "standard"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["url"], "https://example.test/song.mp3")
        self.assertTrue(payload["data"]["quality_satisfied"])

    def test_nextmusic_song_url_alias_accepts_bitrate_quality_field(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")

        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless", "size": 8, "type": "flac"}],
        }) as url_mock:
            response = self.client.post("/api/getSongUrl", json={"id": "185668", "br": "999000"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["requested_level"], "lossless")
        self.assertTrue(payload["data"]["quality_satisfied"])
        url_mock.assert_called_once()
        self.assertEqual(url_mock.call_args.args[1], "lossless")

    def test_nextmusic_song_url_alias_accepts_uppercase_quality_field(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")

        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "exhigh", "size": 4, "type": "mp3"}],
        }) as url_mock:
            response = self.client.post("/song/url/v1", json={"id": "185668", "LEVEL": "320000"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["requested_level"], "exhigh")
        self.assertTrue(payload["data"]["quality_satisfied"])
        self.assertEqual(url_mock.call_args.args[1], "exhigh")

    def test_netease_song_url_alias_accepts_batch_ids_array(self):
        def fake_url(song_id, level, cookies):
            payloads = {
                185668: {"id": 185668, "url": "https://example.test/185668.mp3", "level": "standard", "size": 4, "type": "mp3"},
                185669: {"id": 185669, "url": "", "level": "standard", "size": 0, "type": None, "message": "no url"},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with patch("main.url_v1", side_effect=fake_url) as url_mock:
            response = self.client.get("/song/url/v1?ids=[185668,185669]&level=standard")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"][0]["url"], "https://example.test/185668.mp3")
        self.assertTrue(payload["data"][0]["quality_satisfied"])
        self.assertEqual(payload["data"][1]["url"], "")
        self.assertIn("failure_summary", payload["data"][1])
        self.assertEqual(url_mock.call_count, 2)
        self.assertEqual([call.args[0] for call in url_mock.call_args_list], [185668, 185669])

    def test_netease_song_url_alias_keeps_downgraded_url_in_batch(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")

        def fake_url(song_id, level, cookies):
            payloads = {
                185668: {"id": 185668, "url": "https://example.test/185668.flac", "level": "lossless", "size": 8, "type": "flac"},
                185669: {"id": 185669, "url": "https://example.test/185669.mp3", "level": "exhigh", "size": 4, "type": "mp3"},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with patch("main.url_v1", side_effect=fake_url):
            response = self.client.get("/song/url/v1?ids=[185668,185669]&level=lossless")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"][0]["url"], "https://example.test/185668.flac")
        self.assertTrue(payload["data"][0]["quality_satisfied"])
        self.assertEqual(payload["data"][1]["url"], "https://example.test/185669.mp3")
        self.assertTrue(payload["data"][1]["quality_satisfied"])
        self.assertFalse(payload["data"][1]["quality_downgraded"])
        self.assertEqual(payload["data"][1]["size"], 4)
        self.assertEqual(payload["data"][1]["size_formatted"], "4.00B")

    def test_netease_ecosystem_song_aliases_reuse_compatible_handlers(self):
        with patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
        }), patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                "dt": 240000,
            }],
        }), patch("main.lyric_v1", return_value={"lrc": {"lyric": "lyric"}, "tlyric": {"lyric": "translated"}}):
            url_response = self.client.post("/song/url/v1", json={"id": "185668", "level": "standard"})
            detail_response = self.client.post("/api/song/detail", json={"ids": "185668"})
            lyric_response = self.client.get("/lyric/new?id=185668")

        self.assertEqual(url_response.status_code, 200)
        self.assertEqual(url_response.get_json()["data"]["url"], "https://example.test/song.mp3")
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.get_json()["data"]["name"], "unit song")
        self.assertEqual(lyric_response.status_code, 200)
        self.assertEqual(lyric_response.get_json()["data"]["lrc"], "lyric")

    def test_netease_song_detail_alias_accepts_batch_ids_array(self):
        def fake_detail(song_id, cookies):
            if song_id == 185668:
                return {
                    "code": 200,
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                        "dt": 240000,
                    }],
                }
            return {"code": 200, "songs": []}

        with patch("main.name_v1", side_effect=fake_detail) as detail_mock:
            response = self.client.get("/song/detail?ids=[185668,185669]")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"][0]["name"], "unit song")
        self.assertEqual(payload["data"][0]["singer"], "unit artist")
        self.assertEqual(payload["data"][1]["id"], 185669)
        self.assertEqual(payload["data"][1]["error"], "未找到该歌曲信息")
        self.assertEqual([call.args[0] for call in detail_mock.call_args_list], [185668, 185669])

    def test_nextmusic_music_url_alias_rejects_vivid_without_member_cookie(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.url_v1") as url_mock:
            response = self.client.post("/api/getMusicUrl", json={"id": "185668", "level": "vivid"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")
        url_mock.assert_not_called()

    def test_nextmusic_collection_aliases_return_direct_data(self):
        with patch("main.album_detail", return_value={"id": 456, "name": "album", "songs": [{"id": 1}]}), \
                patch("main.playlist_detail", return_value={"id": 789, "name": "playlist", "tracks": [{"id": 2}]}), \
                patch("main.toplist_detail", return_value=[{"id": 3778678, "name": "toplist"}]):
            album_response = self.client.post("/api/getAlbum", json={"id": "456"})
            playlist_response = self.client.post("/api/playlist_trackall", json={"id": "789"})
            toplist_response = self.client.post("/api/toplist", json={})

        self.assertEqual(album_response.get_json()["data"]["songs"][0]["id"], 1)
        self.assertEqual(playlist_response.get_json()["data"]["tracks"][0]["id"], 2)
        self.assertEqual(toplist_response.get_json()["data"][0]["id"], 3778678)

    def test_netease_ecosystem_collection_aliases_reuse_existing_handlers(self):
        with patch("main.album_detail", return_value={"id": 456, "name": "album", "songs": [{"id": 1}]}) as album_mock, \
                patch("main.playlist_detail", return_value={"id": 789, "name": "playlist", "tracks": [{"id": 2}]}) as playlist_mock, \
                patch("main.toplist_detail", return_value=[{"id": 3778678, "name": "toplist"}]) as toplist_mock, \
                patch("main.artist_top_songs", return_value={"artist": {"id": 12}, "songs": [{"id": 3}]}) as artist_mock:
            album_response = self.client.post("/album/detail", json={"id": "456"})
            playlist_response = self.client.post("/api/playlist/detail", json={"id": "789"})
            toplist_response = self.client.get("/toplist/detail")
            artist_response = self.client.get("/artist/top/song?id=12")

        self.assertEqual(album_response.status_code, 200)
        self.assertEqual(album_response.get_json()["data"]["songs"][0]["id"], 1)
        self.assertEqual(playlist_response.status_code, 200)
        self.assertEqual(playlist_response.get_json()["data"]["tracks"][0]["id"], 2)
        self.assertEqual(toplist_response.status_code, 200)
        self.assertEqual(toplist_response.get_json()["data"][0]["id"], 3778678)
        self.assertEqual(artist_response.status_code, 200)
        self.assertEqual(artist_response.get_json()["data"]["songs"][0]["id"], 3)
        album_mock.assert_called_once()
        playlist_mock.assert_called_once()
        toplist_mock.assert_called_once()
        artist_mock.assert_called_once()

    def test_netease_collection_aliases_pass_request_cookie_to_upstream(self):
        self.cookie_path.unlink(missing_ok=True)
        request_cookie = "MUSIC_U=request_music_u; __csrf=request_csrf"
        with patch("main.album_detail", return_value={"id": 456, "songs": []}) as album_mock, \
                patch("main.playlist_detail", return_value={"id": 789, "tracks": []}) as playlist_mock, \
                patch("main.toplist_detail", return_value=[]) as toplist_mock, \
                patch("main.artist_top_songs", return_value={"artist": {"id": 12}, "songs": []}) as artist_mock:
            self.client.post("/album/detail", json={"id": "456", "cookie": request_cookie})
            self.client.post("/api/playlist/detail", json={"id": "789", "cookie": request_cookie})
            self.client.post("/api/toplist/detail", json={"cookie": request_cookie})
            self.client.post("/artist/top/song", json={"id": "12", "cookie": request_cookie})

        self.assertEqual(album_mock.call_args.args[1]["MUSIC_U"], "request_music_u")
        self.assertEqual(playlist_mock.call_args.args[1]["MUSIC_U"], "request_music_u")
        self.assertEqual(toplist_mock.call_args.args[0]["MUSIC_U"], "request_music_u")
        self.assertEqual(artist_mock.call_args.args[1]["MUSIC_U"], "request_music_u")

    def test_nextmusic_user_playlist_uses_current_account_cookie(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.account_profile", return_value={"userId": 123, "nickname": "unit user"}) as account_mock, \
                patch("main.user_playlists", return_value={
                    "uid": 123,
                    "limit": 30,
                    "offset": 0,
                    "more": False,
                    "playlistCount": 1,
                    "playlists": [{"id": 789, "name": "unit playlist", "trackCount": 2}],
                }) as playlists_mock:
            response = self.client.get("/api/user/playlist")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["user"]["nickname"], "unit user")
        self.assertEqual(payload["data"]["playlists"][0]["id"], 789)
        account_mock.assert_called_once()
        playlists_mock.assert_called_once()
        self.assertEqual(playlists_mock.call_args.args[0], 123)
        self.assertEqual(playlists_mock.call_args.args[1]["MUSIC_U"], "unit_music_u")

    def test_nextmusic_user_playlist_requires_cookie_for_current_account(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.account_profile") as account_mock, patch("main.user_playlists") as playlists_mock:
            response = self.client.get("/api/user/playlist")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")
        account_mock.assert_not_called()
        playlists_mock.assert_not_called()

    def test_nextmusic_search_alias_uses_existing_search_shape(self):
        with patch("main.search_music", return_value=[{"id": 185668, "name": "unit song", "artists": "unit artist"}]) as search_mock:
            response = self.client.post("/api/search", json={"keywords": "unit", "limit": "5"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"][0]["artist_string"], "unit artist")
        self.assertEqual(payload["result"], payload["data"])
        search_mock.assert_called_once()
        self.assertEqual(search_mock.call_args.args[2], 5)
        self.assertEqual(search_mock.call_args.args[3], 1)

    def test_nextmusic_search_alias_passes_collection_search_type(self):
        with patch("main.search_music", return_value=[{"id": 789, "name": "unit playlist", "type": "playlist"}]) as search_mock:
            response = self.client.get("/api/search?keywords=unit&type=1000&limit=3")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"][0]["type"], "playlist")
        self.assertEqual(search_mock.call_args.args[2], 3)
        self.assertEqual(search_mock.call_args.args[3], 1000)

    def test_netease_search_aliases_reuse_search_handler(self):
        with patch("main.search_music", return_value=[{"id": 185668, "name": "unit song", "artists": "unit artist"}]) as search_mock:
            cloud_response = self.client.get("/cloudsearch?keywords=unit&type=1&limit=2")
            get_response = self.client.post("/api/search/get", json={"s": "unit", "type": "10", "limit": "4"})

        self.assertEqual(cloud_response.status_code, 200)
        self.assertEqual(cloud_response.get_json()["data"][0]["artist_string"], "unit artist")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(search_mock.call_count, 2)
        self.assertEqual(search_mock.call_args_list[0].args[0], "unit")
        self.assertEqual(search_mock.call_args_list[0].args[2], 2)
        self.assertEqual(search_mock.call_args_list[0].args[3], 1)
        self.assertEqual(search_mock.call_args_list[1].args[0], "unit")
        self.assertEqual(search_mock.call_args_list[1].args[2], 4)
        self.assertEqual(search_mock.call_args_list[1].args[3], 10)

    def test_artist_songs_alias_returns_playable_song_rows(self):
        with patch("main.artist_top_songs", return_value={
            "artist": {"id": 456, "name": "unit artist"},
            "songs": [{"id": 185668, "name": "unit song", "artists": "unit artist", "album": "unit album"}],
            "songCount": 1,
        }) as artist_mock:
            response = self.client.get("/api/artist/songs?id=456")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["artist"]["name"], "unit artist")
        self.assertEqual(payload["data"]["songs"][0]["id"], 185668)
        artist_mock.assert_called_once()
        self.assertEqual(artist_mock.call_args.args[0], 456)

    def test_artist_feed_returns_paginated_account_events(self):
        with patch.object(main.enhanced_netease, "artist_detail", return_value={
            "data": {
                "artist": {
                    "id": 456,
                    "name": "unit artist",
                    "accountId": 999,
                    "picUrl": "https://example.test/artist.jpg",
                }
            }
        }) as detail_mock, patch.object(main.enhanced_netease, "get", return_value={
            "code": 200,
            "events": [{
                "id": 1001,
                "eventTime": 1710000000000,
                "json": "{\"msg\":\"unit artist posted a studio update\"}",
                "pics": [{"originUrl": "https://example.test/post.jpg"}],
                "user": {"avatarUrl": "https://example.test/account-avatar.jpg"},
            }],
            "more": True,
        }) as get_mock:
            response = self.client.post("/api/artist/feed", json={"id": "456", "limit": 5, "cursor": -1})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        data = payload["data"]
        self.assertEqual(data["mode"], "account_events")
        self.assertTrue(data["more"])
        self.assertEqual(data["nextCursor"], 1710000000000)
        self.assertEqual(data["artist"]["accountId"], "999")
        self.assertEqual(data["items"][0]["eventText"], "unit artist posted a studio update")
        self.assertEqual(data["items"][0]["imageUrl"], "https://example.test/account-avatar.jpg")
        self.assertEqual(data["items"][0]["avatarUrl"], "https://example.test/account-avatar.jpg")
        self.assertEqual(data["items"][0]["imageUrls"], ["https://example.test/post.jpg"])
        detail_mock.assert_called_once()
        get_mock.assert_called_once()
        self.assertEqual(get_mock.call_args.args[0], "/user/event")
        self.assertEqual(get_mock.call_args.args[1]["uid"], 999)
        self.assertEqual(get_mock.call_args.args[1]["lasttime"], -1)
        self.assertEqual(get_mock.call_args.args[1]["limit"], 5)

    def test_artist_feed_falls_back_to_song_stream_with_cursor(self):
        with patch.object(main.enhanced_netease, "artist_detail", return_value={}), \
                patch("main.artist_top_songs", return_value={
                    "artist": {"id": 456, "name": "unit artist", "picUrl": "https://example.test/artist.jpg"},
                    "songs": [
                        {"id": 1, "name": "song one", "artists": "unit artist", "album": "a"},
                        {"id": 2, "name": "song two", "artists": "unit artist", "album": "b"},
                        {"id": 3, "name": "song three", "artists": "unit artist", "album": "c"},
                    ],
                    "songCount": 3,
                }) as artist_mock:
            response = self.client.get("/api/artist/feed?id=456&limit=1&cursor=1")

        self.assertEqual(response.status_code, 200)
        data = response.get_json()["data"]
        self.assertEqual(data["mode"], "work_stream")
        self.assertTrue(data["more"])
        self.assertEqual(data["nextCursor"], 2)
        self.assertEqual(data["items"][0]["id"], "2")
        self.assertEqual(data["items"][0]["feedKind"], "song")
        self.assertEqual(data["artist"]["name"], "unit artist")
        artist_mock.assert_called_once()

    def test_homefeed_refresh_bypasses_cached_payload(self):
        main._homefeed_cache.clear()
        first_payload = {
            "sections": [],
            "officialHydration": {"version": "old"},
        }
        second_payload = {
            "sections": [],
            "officialHydration": {"version": "new"},
        }
        with patch("main.api_service._get_cookies", return_value={"MUSIC_U": "unit-cookie"}), \
                patch("main.build_streaming_homefeed", side_effect=[first_payload, second_payload]), \
                patch("main.enrich_streaming_homefeed", side_effect=lambda payload, _cookies: payload):
            first_response = self.client.get("/api/homefeed")
            cached_response = self.client.get("/api/homefeed")
            refresh_response = self.client.get("/api/homefeed?refresh=1")

        self.assertEqual(first_response.get_json()["data"]["officialHydration"]["version"], "old")
        self.assertEqual(cached_response.get_json()["data"]["officialHydration"]["version"], "old")
        self.assertEqual(refresh_response.get_json()["data"]["officialHydration"]["version"], "new")
        main._homefeed_cache.clear()

    def test_netease_collection_aliases_cover_track_album_and_artist_paths(self):
        with patch("main.playlist_detail", return_value={"id": 789, "tracks": [{"id": 1}]}) as playlist_mock, \
                patch("main.album_detail", return_value={"id": 456, "songs": [{"id": 2}]}) as album_mock, \
                patch("main.artist_top_songs", return_value={"artist": {"id": 12}, "songs": [{"id": 3}]}) as artist_mock:
            playlist_response = self.client.get("/playlist/track/all?id=789")
            album_response = self.client.post("/api/album/songs", json={"id": "456"})
            artist_response = self.client.get("/artists?id=12")

        self.assertEqual(playlist_response.status_code, 200)
        self.assertEqual(playlist_response.get_json()["data"]["tracks"][0]["id"], 1)
        self.assertEqual(album_response.status_code, 200)
        self.assertEqual(album_response.get_json()["data"]["songs"][0]["id"], 2)
        self.assertEqual(artist_response.status_code, 200)
        self.assertEqual(artist_response.get_json()["data"]["songs"][0]["id"], 3)
        playlist_mock.assert_called_once()
        album_mock.assert_called_once()
        artist_mock.assert_called_once()
        self.assertEqual(playlist_mock.call_args.args[0], 789)
        self.assertEqual(album_mock.call_args.args[0], 456)
        self.assertEqual(artist_mock.call_args.args[0], 12)

    def test_nextmusic_comments_returns_target_site_shape(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "comments": [{"commentId": 1, "content": "comment"}],
            "hotComments": [{"commentId": 2, "content": "hot"}],
            "total": 12,
            "more": True,
        }

        with patch("main.requests.get", return_value=response_mock) as get_mock:
            response = self.client.post("/api/getcomments", json={"id": "185668", "pageNo": "2", "pageSize": "10"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["comments"][0]["content"], "comment")
        self.assertEqual(payload["data"]["hotComments"][0]["content"], "hot")
        self.assertEqual(payload["data"]["total"], 12)
        self.assertEqual(payload["data"]["pageNo"], 2)
        self.assertEqual(get_mock.call_args.kwargs["params"]["offset"], 10)

    def test_nextmusic_comments_passes_request_cookie_to_upstream(self):
        self.cookie_path.unlink(missing_ok=True)
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {"code": 200, "comments": [], "hotComments": [], "total": 0, "more": False}

        with patch("main.requests.get", return_value=response_mock) as get_mock:
            response = self.client.post("/api/getcomments", json={
                "id": "185668",
                "cookie": "MUSIC_U=request_music_u; __csrf=request_csrf",
            })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(get_mock.call_args.kwargs["cookies"]["MUSIC_U"], "request_music_u")

    def test_netease_ecosystem_comment_alias_reuses_comment_handler(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "comments": [{"commentId": 1, "content": "comment"}],
            "hotComments": [],
            "total": 1,
            "more": False,
        }

        with patch("main.requests.get", return_value=response_mock) as get_mock:
            response = self.client.get("/comment/music?id=185668&limit=5&pageNo=3")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["comments"][0]["content"], "comment")
        self.assertEqual(payload["data"]["pageSize"], 5)
        self.assertEqual(get_mock.call_args.kwargs["params"]["offset"], 10)

    def test_nextmusic_song_wiki_returns_publish_time(self):
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "publishTime": 1704067200000},
                "dt": 245000,
                "no": 7,
                "alia": ["unit alias"],
            }],
        }):
            response = self.client.post("/api/song/wiki", json={"id": "185668"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["publishTime"], 1704067200000)
        self.assertEqual(payload["data"]["album"], "unit album")
        self.assertEqual(payload["data"]["artists"], "unit artist")
        self.assertEqual(payload["data"]["durationMs"], 245000)
        self.assertEqual(payload["data"]["trackNo"], 7)
        self.assertEqual(payload["data"]["aliases"], ["unit alias"])

    def test_nextmusic_song_wiki_passes_request_cookie_to_upstream(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [],
                "al": {},
            }],
        }) as name_mock:
            response = self.client.post("/api/song/wiki", json={
                "id": "185668",
                "cookie": "MUSIC_U=request_music_u; __csrf=request_csrf",
            })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(name_mock.call_args.args[1]["MUSIC_U"], "request_music_u")

    def test_search_mapping_tolerates_missing_optional_fields(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "result": {"songs": [{"id": 1, "name": "song without cover"}]},
        }
        with patch("music_api.requests.post", return_value=response_mock):
            songs = NeteaseAPI().search_music("test", {}, 1)

        self.assertEqual(songs[0]["artists"], "未知歌手")
        self.assertEqual(songs[0]["album"], "未知专辑")
        self.assertEqual(songs[0]["picUrl"], "")

    def test_search_mapping_exposes_album_and_artist_ids_for_library_flow(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "result": {"songs": [{
                "id": 1,
                "name": "song",
                "ar": [{"id": 10, "name": "artist"}],
                "al": {"id": 20, "name": "album", "picUrl": "https://example.test/pic.jpg"},
            }]},
        }
        with patch("music_api.requests.post", return_value=response_mock):
            songs = NeteaseAPI().search_music("test", {}, 1)

        self.assertEqual(songs[0]["artistIds"], [10])
        self.assertEqual(songs[0]["albumId"], 20)
        self.assertEqual(songs[0]["album"], "album")

    def test_search_mapping_supports_playlist_search_type(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "result": {"playlists": [{
                "id": 789,
                "name": "unit playlist",
                "creator": {"nickname": "unit user"},
                "coverImgUrl": "https://example.test/cover.jpg",
                "trackCount": 12,
                "playCount": 34,
            }]},
        }
        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            playlists = NeteaseAPI().search_music("test", {}, 1, search_type=1000)

        self.assertEqual(playlists[0]["id"], 789)
        self.assertEqual(playlists[0]["type"], "playlist")
        self.assertEqual(playlists[0]["creator"], "unit user")
        self.assertEqual(playlists[0]["trackCount"], 12)
        self.assertEqual(post_mock.call_args.kwargs["data"]["type"], 1000)

    def test_search_mapping_supports_artist_search_type(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "result": {"artists": [{
                "id": 456,
                "name": "unit artist",
                "picUrl": "https://example.test/artist.jpg",
                "albumSize": 8,
                "musicSize": 42,
            }]},
        }
        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            artists = NeteaseAPI().search_music("test", {}, 1, search_type=100)

        self.assertEqual(artists[0]["id"], 456)
        self.assertEqual(artists[0]["type"], "artist")
        self.assertEqual(artists[0]["musicSize"], 42)
        self.assertEqual(artists[0]["albumSize"], 8)
        self.assertEqual(post_mock.call_args.kwargs["data"]["type"], 100)

    def test_account_profile_accepts_account_id_when_profile_is_empty(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "account": {
                "id": 123,
                "userName": "fallback user",
                "vipType": 11,
            },
            "profile": None,
        }

        with patch("music_api.requests.get", return_value=response_mock) as get_mock:
            profile = NeteaseAPI().get_account_profile({"MUSIC_U": "unit_music_u"})

        self.assertEqual(profile["userId"], 123)
        self.assertEqual(profile["nickname"], "fallback user")
        self.assertEqual(profile["vipType"], 11)
        self.assertEqual(profile["raw"]["id"], 123)
        self.assertEqual(get_mock.call_args.kwargs["cookies"]["MUSIC_U"], "unit_music_u")

    def test_artist_top_songs_mapping_returns_playable_rows(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "artist": {"id": 456, "name": "unit artist", "picUrl": "https://example.test/artist.jpg"},
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"id": 456, "name": "unit artist"}],
                "al": {"id": 789, "name": "unit album", "picUrl": "https://example.test/album.jpg"},
            }],
        }
        with patch("music_api.requests.get", return_value=response_mock) as get_mock:
            payload = NeteaseAPI().get_artist_top_songs(456, {})

        self.assertEqual(payload["artist"]["name"], "unit artist")
        self.assertEqual(payload["songCount"], 1)
        self.assertEqual(payload["songs"][0]["artists"], "unit artist")
        self.assertEqual(payload["songs"][0]["albumId"], 789)
        self.assertEqual(get_mock.call_args.kwargs["params"]["id"], 456)

    def test_song_url_request_merges_member_cookie_and_desktop_headers(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.flac"}]}'

        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            result = NeteaseAPI().get_song_url(185668, "lossless", {
                "MUSIC_U": "unit_music_u",
                "__csrf": "unit_csrf",
            })

        self.assertEqual(result["code"], 200)
        kwargs = post_mock.call_args.kwargs
        self.assertEqual(kwargs["cookies"]["MUSIC_U"], "unit_music_u")
        self.assertEqual(kwargs["cookies"]["__csrf"], "unit_csrf")
        self.assertEqual(kwargs["cookies"]["appver"], "8.9.70")
        self.assertEqual(kwargs["headers"]["Origin"], "https://music.163.com")
        self.assertEqual(kwargs["headers"]["Content-Type"], "application/x-www-form-urlencoded")
        self.assertIn("params", kwargs["data"])

    def test_song_url_falls_back_when_first_payload_returns_empty_url(self):
        api = NeteaseAPI()
        responses = [
            '{"code": 200, "data": [{"id": 185668, "url": "", "level": "standard"}]}',
            '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.m4a", "level": "standard"}]}',
        ]
        seen_payloads = []

        def fake_encrypt(url, payload, compact_json=True):
            seen_payloads.append(payload)
            return f"params-{len(seen_payloads)}"

        def fake_post(url, params, cookies):
            return responses.pop(0)

        with patch.object(api.crypto_utils, "encrypt_params", side_effect=fake_encrypt), \
                patch.object(api.http_client, "post_request", side_effect=fake_post) as post_mock:
            result = api.get_song_url(185668, "standard", {"MUSIC_U": "unit_music_u"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.m4a")
        self.assertEqual(post_mock.call_count, 2)
        self.assertEqual([item["variant"] for item in result["parse_attempts"]], ["desktop", "legacy_ids"])
        self.assertEqual(seen_payloads[0]["ids"], [185668])
        self.assertEqual(seen_payloads[1]["ids"], "[185668]")
        self.assertEqual(seen_payloads[1]["encodeType"], "aac")

    def test_song_url_falls_back_when_first_payload_raises_api_error(self):
        api = NeteaseAPI()
        responses = [
            APIException("temporary eapi failure"),
            '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.m4a", "level": "standard"}]}',
        ]

        def fake_post(url, params, cookies):
            response = responses.pop(0)
            if isinstance(response, Exception):
                raise response
            return response

        with patch.object(api.http_client, "post_request", side_effect=fake_post) as post_mock:
            result = api.get_song_url(185668, "standard", {"MUSIC_U": "unit_music_u"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.m4a")
        self.assertEqual(post_mock.call_count, 2)
        self.assertEqual(result["parse_attempts"][0]["variant"], "desktop")
        self.assertIn("temporary eapi failure", result["parse_attempts"][0]["error"])
        self.assertEqual(result["parse_attempts"][1]["variant"], "legacy_ids")

    def test_song_url_vivid_uses_mp4_payload(self):
        api = NeteaseAPI()
        seen_payloads = []

        def fake_encrypt(url, payload, compact_json=True):
            seen_payloads.append(payload)
            return "params"

        with patch.object(api.crypto_utils, "encrypt_params", side_effect=fake_encrypt), \
                patch.object(api.http_client, "post_request", return_value='{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.mp4", "level": "vivid"}]}'):
            result = api.get_song_url(185668, "vivid", {"MUSIC_U": "unit_music_u"})

        self.assertEqual(result["data"][0]["level"], "vivid")
        self.assertEqual(seen_payloads[0]["encodeType"], "mp4")

    def test_song_url_normalizes_quality_alias_at_api_boundary(self):
        api = NeteaseAPI()
        seen_payloads = []

        def fake_encrypt(url, payload, compact_json=True):
            seen_payloads.append(payload)
            return "params"

        with patch.object(api.crypto_utils, "encrypt_params", side_effect=fake_encrypt), \
                patch.object(api.http_client, "post_request", return_value='{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless"}]}'):
            result = api.get_song_url(185668, "SQ", {"MUSIC_U": "unit_music_u"})

        self.assertEqual(result["data"][0]["level"], "lossless")
        self.assertEqual(seen_payloads[0]["level"], "lossless")
        self.assertEqual(seen_payloads[0]["encodeType"], "flac")

    def test_song_url_uses_weapi_when_eapi_member_payloads_return_empty_url(self):
        api = NeteaseAPI()
        eapi_empty = '{"code": 200, "data": [{"id": 185668, "url": "", "level": "lossless"}]}'
        weapi_ok = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless"}]}'

        with patch.object(api.http_client, "post_request", side_effect=[eapi_empty, eapi_empty, eapi_empty]) as eapi_mock, \
                patch.object(api.crypto_utils, "weapi_encrypt", return_value={"params": "p", "encSecKey": "s"}) as encrypt_mock, \
                patch.object(api.http_client, "post_form_request", return_value=weapi_ok) as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.flac")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertEqual(result["parse_attempts"][-1]["transport"], "weapi")
        self.assertEqual(result["parse_attempts"][-1]["variant"], "web_fallback")
        self.assertTrue(result["parse_attempts"][-1]["quality_satisfied"])
        encrypt_payload = encrypt_mock.call_args.args[0]
        self.assertEqual(encrypt_payload["ids"], [185668])
        self.assertEqual(encrypt_payload["level"], "lossless")
        self.assertEqual(encrypt_payload["csrf_token"], "unit_csrf")
        self.assertEqual(weapi_mock.call_args.args[0], APIConstants.SONG_URL_WEAPI_V1)
        self.assertEqual(weapi_mock.call_args.args[2]["MUSIC_U"], "unit_music_u")

    def test_song_url_accepts_upstream_compatible_eapi_payload_before_weapi(self):
        api = NeteaseAPI()
        eapi_empty = '{"code": 200, "data": [{"id": 185668, "url": "", "level": "lossless"}]}'
        upstream_ok = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/upstream.flac", "level": "lossless"}]}'
        seen_payloads = []
        seen_compact_modes = []

        def fake_encrypt(url, payload, compact_json=True):
            seen_payloads.append(payload)
            seen_compact_modes.append(compact_json)
            return f"params-{len(seen_payloads)}"

        with patch.object(api.crypto_utils, "encrypt_params", side_effect=fake_encrypt), \
                patch.object(api.http_client, "post_request", side_effect=[eapi_empty, eapi_empty, upstream_ok]) as eapi_mock, \
                patch.object(api.http_client, "post_form_request") as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/upstream.flac")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertEqual([item["variant"] for item in result["parse_attempts"]], [
            "desktop",
            "legacy_ids",
            "upstream_compatible",
        ])
        self.assertTrue(result["parse_attempts"][-1]["quality_satisfied"])
        self.assertNotIn("upstream.flac", json.dumps(result["parse_attempts"], ensure_ascii=False))
        self.assertEqual(json.loads(seen_payloads[0]["header"])["appver"], "8.9.70")
        self.assertEqual(json.loads(seen_payloads[2]["header"])["appver"], "")
        self.assertEqual(seen_compact_modes, [True, True, False])
        weapi_mock.assert_not_called()

    def test_song_url_continues_after_downgraded_eapi_until_quality_satisfied(self):
        api = NeteaseAPI()
        downgraded = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard"}]}'
        lossless = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless"}]}'

        with patch.object(api.http_client, "post_request", side_effect=[downgraded, downgraded, downgraded]) as eapi_mock, \
                patch.object(api.crypto_utils, "weapi_encrypt", return_value={"params": "p", "encSecKey": "s"}), \
                patch.object(api.http_client, "post_form_request", return_value=lossless) as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.flac")
        self.assertEqual(result["data"][0]["level"], "lossless")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertTrue(result["parse_attempts"][0]["quality_downgraded"])
        self.assertTrue(result["parse_attempts"][-1]["quality_satisfied"])
        weapi_mock.assert_called_once()

    def test_song_url_returns_best_downgraded_url_only_after_all_quality_probes_fail(self):
        api = NeteaseAPI()
        downgraded = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard"}]}'

        with patch.object(api.http_client, "post_request", side_effect=[downgraded, downgraded, downgraded]) as eapi_mock, \
                patch.object(api.crypto_utils, "weapi_encrypt", return_value={"params": "p", "encSecKey": "s"}), \
                patch.object(api.http_client, "post_form_request", return_value=downgraded) as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.mp3")
        self.assertEqual(result["data"][0]["level"], "standard")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertEqual(len(result["parse_attempts"]), 4)
        self.assertTrue(result["parse_attempts"][0]["quality_downgraded"])
        self.assertTrue(result["parse_attempts"][-1]["quality_downgraded"])
        weapi_mock.assert_called_once()

    def test_song_url_uses_weapi_when_eapi_member_payloads_raise_api_error(self):
        api = NeteaseAPI()
        weapi_ok = '{"code": 200, "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "lossless"}]}'

        with patch.object(api.http_client, "post_request", side_effect=[
                APIException("temporary eapi failure"),
                APIException("alternate eapi failure"),
                APIException("upstream compatible eapi failure"),
        ]) as eapi_mock, \
                patch.object(api.crypto_utils, "weapi_encrypt", return_value={"params": "p", "encSecKey": "s"}) as encrypt_mock, \
                patch.object(api.http_client, "post_form_request", return_value=weapi_ok) as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.flac")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertEqual(len(result["parse_attempts"]), 4)
        self.assertIn("upstream compatible eapi failure", result["parse_attempts"][2]["error"])
        self.assertTrue(result["parse_attempts"][-1]["quality_satisfied"])
        self.assertEqual(encrypt_mock.call_args.args[0]["level"], "lossless")
        self.assertEqual(weapi_mock.call_args.args[0], APIConstants.SONG_URL_WEAPI_V1)

    def test_song_url_keeps_eapi_empty_result_when_weapi_response_is_malformed(self):
        api = NeteaseAPI()
        eapi_empty = '{"code": 200, "data": [{"id": 185668, "url": "", "level": "lossless", "message": "no url"}]}'

        with patch.object(api.http_client, "post_request", side_effect=[eapi_empty, eapi_empty, eapi_empty]) as eapi_mock, \
                patch.object(api.crypto_utils, "weapi_encrypt", return_value={"params": "p", "encSecKey": "s"}), \
                patch.object(api.http_client, "post_form_request", return_value="<html>blocked</html>") as weapi_mock:
            result = api.get_song_url(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

        self.assertEqual(result["data"][0]["url"], "")
        self.assertEqual(result["data"][0]["message"], "no url")
        self.assertEqual(eapi_mock.call_count, 3)
        self.assertEqual(len(result["parse_attempts"]), 4)
        self.assertEqual(result["parse_attempts"][-1]["transport"], "weapi")
        self.assertTrue(result["parse_attempts"][-1]["error"])
        weapi_mock.assert_called_once()

    def test_song_url_does_not_fallback_when_first_payload_has_url(self):
        api = NeteaseAPI()
        with patch.object(api.http_client, "post_request", return_value='{"code": 200, "data": [{"url": "https://example.test/song.flac", "level": "lossless"}]}') as post_mock:
            result = api.get_song_url(185668, "lossless", {})

        self.assertEqual(result["data"][0]["url"], "https://example.test/song.flac")
        self.assertEqual(post_mock.call_count, 1)

    def test_eapi_encrypt_uses_compact_json_payload(self):
        captured = {}

        def fake_hash_hex_digest(text):
            captured["text"] = text
            return "0" * 32

        with patch.object(CryptoUtils, "hash_hex_digest", side_effect=fake_hash_hex_digest):
            encrypted = CryptoUtils.encrypt_params(APIConstants.SONG_URL_V1, {"ids": [185668], "level": "standard"})

        self.assertIsInstance(encrypted, str)
        self.assertIn('{"ids":[185668],"level":"standard"}', captured["text"])
        self.assertNotIn('"ids": [185668]', captured["text"])

    def test_eapi_encrypt_can_match_upstream_default_json_payload(self):
        captured = {}

        def fake_hash_hex_digest(text):
            captured["text"] = text
            return "0" * 32

        with patch.object(CryptoUtils, "hash_hex_digest", side_effect=fake_hash_hex_digest):
            encrypted = CryptoUtils.encrypt_params(
                APIConstants.SONG_URL_V1,
                {"ids": [185668], "level": "lossless"},
                compact_json=False,
            )

        self.assertIsInstance(encrypted, str)
        self.assertIn('"ids": [185668]', captured["text"])
        self.assertIn('"level": "lossless"', captured["text"])

    def test_qr_login_uses_eapi_endpoint_first(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code":200,"unikey":"mock-key"}'

        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            manager = QRLoginManager()
            key = manager.generate_qr_key()

        self.assertEqual(key, "mock-key")
        self.assertEqual(manager.last_qr_provider, "eapi")
        self.assertEqual(post_mock.call_args.args[0], APIConstants.QR_UNIKEY_API)
        data = post_mock.call_args.kwargs["data"]
        self.assertIn("params", data)

    def test_qr_login_falls_back_to_weapi_key_endpoint(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code":200,"unikey":"mock-key"}'

        manager = QRLoginManager()
        with patch.object(manager, "_generate_qr_key_eapi", side_effect=APIException("eapi down")), \
                patch("music_api.requests.post", return_value=response_mock) as post_mock:
            key = manager.generate_qr_key()

        self.assertEqual(key, "mock-key")
        self.assertEqual(manager.last_qr_provider, "weapi")
        self.assertEqual(post_mock.call_args.args[0], APIConstants.QR_UNIKEY_WEAPI)

    def test_qr_create_uses_app_deeplink_with_web_fallback(self):
        with patch.object(QRLoginManager, "generate_qr_key", return_value="mock-key"):
            result = QRLoginManager().create_qr_login()

        self.assertTrue(result["success"])
        self.assertEqual(result["qr_provider"], "eapi")
        self.assertEqual(result["qr_url"], "https://music.163.com/login?codekey=mock-key")
        self.assertEqual(result["app_qr_url"], "orpheus://orpheus/login?codekey=mock-key")

    def test_qr_status_extracts_music_u_from_set_cookie_header(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code":803}'
        response_mock.cookies = []
        response_mock.headers = {
            "Set-Cookie": "MUSIC_U=unit_music_u; Expires=Wed, 21 Oct 2030 07:28:00 GMT; Path=/, __csrf=unit_csrf; Path=/"
        }

        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            code, cookies = QRLoginManager().check_qr_login("mock-key")

        self.assertEqual(code, 803)
        self.assertEqual(cookies["MUSIC_U"], "unit_music_u")
        self.assertEqual(cookies["__csrf"], "unit_csrf")
        self.assertEqual(post_mock.call_args.args[0], APIConstants.QR_LOGIN_API)

    def test_qr_status_extracts_merged_set_cookie_values(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code":803}'
        response_mock.cookies = []
        response_mock.headers = {
            "Set-Cookie": "MUSIC_U=unit_music_u; Path=/; HttpOnly, NMTID=unit_nmtid; Path=/, __csrf=unit_csrf; Path=/"
        }

        with patch("music_api.requests.post", return_value=response_mock):
            code, cookies = QRLoginManager().check_qr_login("mock-key")

        self.assertEqual(code, 803)
        self.assertEqual(cookies["MUSIC_U"], "unit_music_u")
        self.assertEqual(cookies["NMTID"], "unit_nmtid")
        self.assertEqual(cookies["__csrf"], "unit_csrf")

    def test_qr_status_extracts_cookie_from_json_body(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.text = '{"code":803,"cookie":"MUSIC_U=json_music_u; __csrf=json_csrf; NMTID=json_nmtid"}'
        response_mock.cookies = []
        response_mock.headers = {}

        with patch("music_api.requests.post", return_value=response_mock):
            code, cookies = QRLoginManager().check_qr_login("mock-key")

        self.assertEqual(code, 803)
        self.assertEqual(cookies["MUSIC_U"], "json_music_u")
        self.assertEqual(cookies["__csrf"], "json_csrf")

    def test_qr_status_falls_back_when_preferred_provider_has_no_music_u(self):
        manager = QRLoginManager()
        with patch.object(manager, "_check_qr_login_eapi", return_value=(803, {})) as eapi_mock, \
                patch.object(manager, "_check_qr_login_weapi", return_value=(803, {"MUSIC_U": "weapi_music_u"})) as weapi_mock:
            code, cookies = manager.check_qr_login("mock-key", "eapi")

        self.assertEqual(code, 803)
        self.assertEqual(cookies["MUSIC_U"], "weapi_music_u")
        eapi_mock.assert_called_once_with("mock-key")
        weapi_mock.assert_called_once_with("mock-key")

    def test_qr_status_falls_back_when_preferred_provider_request_fails(self):
        manager = QRLoginManager()
        with patch.object(manager, "_check_qr_login_eapi", side_effect=music_api.requests.RequestException("eapi down")), \
                patch.object(manager, "_check_qr_login_weapi", return_value=(801, {})):
            code, cookies = manager.check_qr_login("mock-key", "eapi")

        self.assertEqual(code, 801)
        self.assertEqual(cookies, {})

    def test_song_detail_can_reuse_member_cookie(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "songs": [{"id": 185668, "name": "unit song"}],
        }

        with patch("music_api.requests.post", return_value=response_mock) as post_mock:
            result = NeteaseAPI().get_song_detail(185668, {"MUSIC_U": "unit_music_u"})

        self.assertEqual(result["songs"][0]["id"], 185668)
        kwargs = post_mock.call_args.kwargs
        self.assertEqual(kwargs["cookies"]["MUSIC_U"], "unit_music_u")
        self.assertEqual(kwargs["cookies"]["appver"], "8.9.70")

    def test_album_mapping_prefers_pic_url_and_tolerates_missing_artist(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "album": {"id": 1, "name": "album"},
            "songs": [{"id": 2, "name": "song", "al": {"name": "album", "picUrl": "https://example.test/pic.jpg"}}],
        }
        with patch("music_api.requests.get", return_value=response_mock):
            album = NeteaseAPI().get_album_detail(1, {})

        self.assertEqual(album["artist"], "")
        self.assertEqual(album["songs"][0]["artists"], "未知歌手")
        self.assertEqual(album["songs"][0]["picUrl"], "https://example.test/pic.jpg")

    def test_toplist_mapping_returns_playlist_rows(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "list": [{
                "id": 3778678,
                "name": "toplist",
                "coverImgUrl": "https://example.test/top.jpg",
                "description": "瀹樻柟姒滃崟",
                "updateFrequency": "姣忓ぉ鏇存柊",
                "trackCount": 100,
                "tracks": [{"first": "Song", "second": "Artist"}],
            }],
        }
        with patch("music_api.requests.get", return_value=response_mock):
            top_lists = NeteaseAPI().get_toplist({})

        self.assertEqual(top_lists[0]["id"], 3778678)
        self.assertEqual(top_lists[0]["name"], "toplist")
        self.assertEqual(top_lists[0]["tracks"][0]["second"], "Artist")

    def test_user_playlist_mapping_returns_compact_playlist_rows(self):
        response_mock = Mock()
        response_mock.raise_for_status.return_value = None
        response_mock.json.return_value = {
            "code": 200,
            "more": False,
            "playlist": [{
                "id": 789,
                "name": "unit playlist",
                "coverImgUrl": "https://example.test/cover.jpg",
                "description": "desc",
                "trackCount": 12,
                "playCount": 34,
                "subscribed": False,
                "creator": {"nickname": "unit user", "userId": 123},
            }],
        }

        with patch("music_api.requests.get", return_value=response_mock) as get_mock:
            playlists = NeteaseAPI().get_user_playlists(123, {"MUSIC_U": "unit_music_u"}, limit=20, offset=10)

        self.assertEqual(playlists["uid"], 123)
        self.assertEqual(playlists["limit"], 20)
        self.assertEqual(playlists["offset"], 10)
        self.assertEqual(playlists["playlistCount"], 1)
        self.assertEqual(playlists["playlists"][0]["name"], "unit playlist")
        self.assertEqual(playlists["playlists"][0]["creator"], "unit user")
        self.assertEqual(get_mock.call_args.kwargs["params"], {"uid": 123, "limit": 20, "offset": 10})

    def test_download_json_reuses_resolved_music_info(self):
        expected_info = {}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "mock.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                expected_info["music_id"] = music_id
                expected_info["quality"] = quality
                expected_info["music_info"] = music_info
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                    "dt": 240000,
                    "no": 1,
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.flac", "level": "standard", "size": 4, "type": "flac"}],
            }), patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/download", json={"id": "185668", "quality": "standard", "format": "json"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["result"], payload["data"])
        self.assertEqual(payload["data"]["music_id"], "185668")
        self.assertEqual(expected_info["music_id"], 185668)
        self.assertEqual(expected_info["quality"], "standard")
        self.assertIsInstance(expected_info["music_info"], MusicInfo)
        self.assertEqual(expected_info["music_info"].download_url, "https://example.test/song.flac")

    def test_download_accepts_song_url_and_normalizes_id(self):
        expected_info = {}

        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "mock.mp3"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                expected_info["music_id"] = music_id
                expected_info["quality"] = quality
                expected_info["music_info"] = music_info
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": "https://example.test/pic.jpg"},
                    "dt": 240000,
                    "no": 1,
                }],
            }) as name_mock, patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
            }) as url_mock, patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/download", json={
                    "url": "https://music.163.com/#/song?id=185668",
                    "quality": "standard",
                    "format": "json",
                })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(expected_info["music_id"], 185668)
        name_mock.assert_called_once_with(185668, {})
        url_mock.assert_called_once_with(185668, "standard", {})

    def test_download_blocks_quality_downgrade(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 185668,
                "name": "unit song",
                "ar": [{"name": "unit artist"}],
                "al": {"name": "unit album", "picUrl": ""},
                "dt": 240000,
                "no": 1,
            }],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "exhigh", "size": 4, "type": "mp3"}],
        }), patch.object(main.api_service.downloader, "download_music_file") as download_mock:
            response = self.client.post("/download", json={"id": "185668", "quality": "lossless", "format": "json"})

        self.assertEqual(response.status_code, 409)
        payload = response.get_json()
        self.assertEqual(payload["error_code"], "QUALITY_DOWNGRADED")
        self.assertFalse(payload["data"]["quality_satisfied"])
        self.assertTrue(payload["data"]["quality_downgraded"])
        self.assertEqual(payload["data"]["api_level"], "exhigh")
        download_mock.assert_not_called()

    def test_download_accepts_common_quality_alias(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        expected_info = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "unit.flac"
            fake_path.write_bytes(b"mock")

            def fake_download(music_id, quality="standard", music_info=None):
                expected_info["music_id"] = music_id
                expected_info["quality"] = quality
                expected_info["music_info"] = music_info
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 120000,
                    "no": 1,
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{
                    "id": 185668,
                    "url": "https://example.test/song.flac",
                    "level": "lossless",
                    "size": 4,
                    "type": "flac",
                }],
            }) as url_mock, patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/download", json={
                    "id": "185668",
                    "quality": "SQ",
                    "format": "json",
                })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()["data"]
        self.assertEqual(payload["quality"], "lossless")
        self.assertTrue(payload["quality_satisfied"])
        self.assertEqual(expected_info["music_id"], 185668)
        self.assertEqual(expected_info["quality"], "lossless")
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "unit_music_u", "__csrf": "unit_csrf"})

    def test_download_file_response_exposes_local_save_path_headers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_path = Path(tmpdir) / "mock.mp3"
            fake_path.write_bytes(b"mock")

            with patch("main.name_v1", return_value={
                "code": 200,
                "songs": [{
                    "id": 185668,
                    "name": "unit song",
                    "ar": [{"name": "unit artist"}],
                    "al": {"name": "unit album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
            }), patch("main.url_v1", return_value={
                "code": 200,
                "data": [{"id": 185668, "url": "https://example.test/song.mp3", "level": "standard", "size": 4, "type": "mp3"}],
            }), patch.object(main.api_service.downloader, "download_music_file", return_value=DownloadResult(
                success=True,
                file_path=str(fake_path),
                file_size=4,
            )):
                response = self.client.post("/download", json={"id": "185668", "quality": "standard"})
                response.get_data()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(unquote(response.headers["X-Download-Filename"]), "mock.mp3")
                self.assertEqual(unquote(response.headers["X-Download-Local-Path"]), str(fake_path.absolute()))
                self.assertEqual(unquote(response.headers["X-Download-Dir"]), str(main.api_service.downloads_path.absolute()))
                response.close()

    def test_batch_download_saves_only_satisfied_quality_items(self):
        self.cookie_path.write_text("MUSIC_U=unit_music_u; __csrf=unit_csrf", encoding="utf-8")
        download_calls = []

        def fake_name(song_id, cookies):
            return {
                "code": 200,
                "songs": [{
                    "id": song_id,
                    "name": f"song {song_id}",
                    "ar": [{"name": "artist"}],
                    "al": {"name": "album", "picUrl": ""},
                    "dt": 240000,
                    "no": 1,
                }],
                "privileges": [{"playMaxBrLevel": "lossless", "downloadMaxBrLevel": "lossless"}],
            }

        def fake_url(song_id, level, cookies):
            payloads = {
                1: {"url": "https://example.test/1.flac", "level": "lossless", "type": "flac", "size": 4},
                2: {"url": "https://example.test/2.mp3", "level": "exhigh", "type": "mp3", "size": 4},
            }
            return {"code": 200, "data": [payloads[song_id]]}

        with tempfile.TemporaryDirectory() as tmpdir:
            def fake_download(music_id, quality="standard", music_info=None):
                download_calls.append((music_id, quality, music_info))
                fake_path = Path(tmpdir) / f"{music_id}.flac"
                fake_path.write_bytes(b"mock")
                return DownloadResult(success=True, file_path=str(fake_path), file_size=4, music_info=music_info)

            with patch("main.name_v1", side_effect=fake_name), \
                    patch("main.url_v1", side_effect=fake_url), \
                    patch.object(main.api_service.downloader, "download_music_file", side_effect=fake_download):
                response = self.client.post("/api/batch-download", json={
                    "song_ids": "1,2,2",
                    "quality": "lossless",
                })

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        data = payload["data"]
        self.assertEqual(payload["code"], 200)
        self.assertEqual(data["summary"]["total"], 2)
        self.assertEqual(data["summary"]["downloaded_count"], 1)
        self.assertEqual(data["summary"]["downgraded_count"], 1)
        self.assertEqual(data["summary"]["downloaded_song_ids"], ["1"])
        self.assertEqual([item["status"] for item in data["results"]], ["downloaded", "downgraded"])
        self.assertEqual(len(download_calls), 1)
        self.assertEqual(download_calls[0][0], 1)
        self.assertIsInstance(download_calls[0][2], MusicInfo)

    def test_batch_download_requires_member_cookie_for_member_quality(self):
        self.cookie_path.unlink(missing_ok=True)
        response = self.client.post("/api/batch-download", json={"song_ids": "1", "quality": "lossless"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "MEMBER_COOKIE_MISSING")

    def test_batch_download_accepts_json_array_song_ids(self):
        self.cookie_path.unlink(missing_ok=True)
        with patch("main.name_v1", return_value={
            "code": 200,
            "songs": [{
                "id": 1,
                "name": "song",
                "ar": [{"name": "artist"}],
                "al": {"name": "album", "picUrl": ""},
                "dt": 240000,
                "no": 1,
            }],
        }), patch("main.url_v1", return_value={
            "code": 200,
            "data": [{"id": 1, "url": "", "level": "standard", "size": 0}],
        }):
            response = self.client.post("/api/batch-download", json={"song_ids": "[1,1]", "quality": "standard"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["data"]["summary"]["total"], 1)
        self.assertEqual(payload["data"]["results"][0]["song_id"], "1")

    def test_batch_download_limits_batch_size(self):
        song_ids = ",".join(str(index) for index in range(1, 22))
        response = self.client.post("/api/batch-download", json={"song_ids": song_ids, "quality": "standard"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error_code"], "TOO_MANY_SONG_IDS")

    def test_downloader_get_music_info_reuses_cookie_for_detail(self):
        downloader = MusicDownloader(download_dir=self.tmpdir.name)
        with patch("music_downloader.load_cookies", return_value={"MUSIC_U": "unit_music_u"}), \
                patch.object(downloader.api, "get_song_url", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 4}],
                }) as url_mock, \
                patch.object(downloader.api, "get_song_detail", return_value={
                    "code": 200,
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album", "picUrl": ""},
                    }],
                }) as detail_mock, \
                patch.object(downloader.api, "get_lyric", return_value={}):
            info = downloader.get_music_info(185668, "lossless")

        self.assertEqual(info.download_url, "https://example.test/song.flac")
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "unit_music_u"})
        detail_mock.assert_called_once_with(185668, {"MUSIC_U": "unit_music_u"})

    def test_downloader_get_music_info_accepts_inline_cookies(self):
        downloader = MusicDownloader(download_dir="downloads")
        cookies = {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"}
        with patch("music_downloader.load_cookies") as load_mock, \
                patch.object(downloader.api, "get_song_url", return_value={
                    "code": 200,
                    "data": [{"url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 4}],
                }) as url_mock, \
                patch.object(downloader.api, "get_song_detail", return_value={
                    "code": 200,
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album", "picUrl": ""},
                    }],
                }), \
                patch.object(downloader.api, "get_lyric", return_value={}):
            info = downloader.get_music_info(185668, "lossless", cookies=cookies)

        self.assertEqual(info.download_url, "https://example.test/song.flac")
        load_mock.assert_not_called()
        url_mock.assert_called_once_with(185668, "lossless", cookies)

    def test_downloader_get_music_info_rejects_quality_downgrade(self):
        downloader = MusicDownloader(download_dir="downloads")
        with patch.object(downloader.api, "get_song_url", return_value={
            "code": 200,
            "data": [{"url": "https://example.test/song.mp3", "level": "exhigh", "type": "mp3", "size": 4}],
        }), patch.object(downloader.api, "get_song_detail") as detail_mock:
            with self.assertRaises(DownloadException):
                downloader.get_music_info(185668, "lossless", cookies={"MUSIC_U": "inline_music_u"})

        detail_mock.assert_not_called()

    def test_downloader_get_music_info_rejects_exact_format_mismatch(self):
        downloader = MusicDownloader(download_dir="downloads")
        with patch.object(downloader.api, "get_song_url", return_value={
            "code": 200,
            "data": [{"url": "https://example.test/song.flac", "level": "hires", "type": "flac", "size": 4}],
        }), patch.object(downloader.api, "get_song_detail") as detail_mock:
            with self.assertRaises(DownloadException) as ctx:
                downloader.get_music_info(185668, "dolby", cookies={"MUSIC_U": "inline_music_u"})

        self.assertIn("does not satisfy requested dolby", str(ctx.exception))
        detail_mock.assert_not_called()

    def test_downloader_get_music_info_normalizes_quality_alias(self):
        downloader = MusicDownloader(download_dir="downloads")
        cookies = {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"}
        with patch.object(downloader.api, "get_song_url", return_value={
            "code": 200,
            "data": [{"url": "https://example.test/song.flac", "level": "lossless", "type": "flac", "size": 4}],
        }) as url_mock, \
                patch.object(downloader.api, "get_song_detail", return_value={
                    "code": 200,
                    "songs": [{
                        "id": 185668,
                        "name": "unit song",
                        "ar": [{"name": "unit artist"}],
                        "al": {"name": "unit album", "picUrl": ""},
                    }],
                }), \
                patch.object(downloader.api, "get_lyric", return_value={}):
            info = downloader.get_music_info(185668, "SQ", cookies=cookies)

        self.assertEqual(info.quality, "lossless")
        url_mock.assert_called_once_with(185668, "lossless", cookies)

    def test_downloader_file_path_includes_normalized_quality(self):
        downloader = MusicDownloader(download_dir=self.tmpdir.name)
        base_info = dict(
            id=185668,
            name="unit song",
            artists="unit artist",
            album="unit album",
            pic_url="",
            duration=240,
            track_number=1,
            download_url="https://example.test/song.mp3",
            file_type="mp3",
            file_size=4,
        )
        standard_path = downloader._build_file_path(MusicInfo(**base_info, quality="standard"))
        lossless_path = downloader._build_file_path(MusicInfo(**base_info, quality="SQ"))

        self.assertNotEqual(standard_path, lossless_path)
        self.assertEqual(standard_path.name, "unit artist - unit song [standard].mp3")
        self.assertEqual(lossless_path.name, "unit artist - unit song [lossless].mp3")

    def test_downloader_download_music_file_passes_inline_cookies_to_info_lookup(self):
        downloader = MusicDownloader(download_dir=self.tmpdir.name)
        cookies = {"MUSIC_U": "inline_music_u"}
        info = MusicInfo(
            id=185668,
            name="unit song",
            artists="unit artist",
            album="unit album",
            pic_url="",
            duration=240,
            track_number=1,
            download_url="https://example.test/song.mp3",
            file_type="mp3",
            file_size=4,
            quality="lossless",
        )
        with patch.object(downloader, "get_music_info", return_value=info) as info_mock, \
                patch("music_downloader.requests.get") as get_mock, \
                patch.object(downloader, "_write_metadata_with_ffmpeg", return_value=True):
            get_mock.return_value.raise_for_status.return_value = None
            get_mock.return_value.iter_content.return_value = [b"audio"]
            result = downloader.download_music_file(185668, "lossless", cookies=cookies)

        self.assertTrue(result.success)
        info_mock.assert_called_once_with(185668, "lossless", cookies=cookies)


if __name__ == "__main__":
    unittest.main()





