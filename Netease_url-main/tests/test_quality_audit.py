import json
import unittest
from dataclasses import asdict
from unittest.mock import patch

from tools import quality_audit


class QualityAuditTests(unittest.TestCase):
    def test_audit_uses_inline_cookie_without_leaking_values(self):
        with patch("tools.quality_audit.name_v1", return_value={
            "songs": [{"id": 185668, "name": "unit song", "ar": []}],
        }) as name_mock, patch("tools.quality_audit.url_v1", return_value={
            "code": 200,
            "data": [{
                "url": "https://example.test/song.flac",
                "level": "lossless",
                "type": "flac",
                "size": 10,
                "br": 900000,
            }],
        }) as url_mock:
            report = quality_audit.audit_one(
                185668,
                "lossless",
                False,
                "ffprobe",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            )

        self.assertTrue(report.passed)
        self.assertTrue(report.api["quality_satisfied"])
        self.assertEqual(report.api["cookie"]["source"], "argument")
        name_mock.assert_called_once_with(185668, {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"})
        url_mock.assert_called_once_with(185668, "lossless", {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"})

        report_text = json.dumps(asdict(report), ensure_ascii=False)
        self.assertNotIn("inline_music_u", report_text)
        self.assertNotIn("inline_csrf", report_text)

    def test_audit_normalizes_common_quality_alias(self):
        with patch("tools.quality_audit.name_v1", return_value={
            "songs": [{"id": 185668, "name": "unit song", "ar": []}],
        }), patch("tools.quality_audit.url_v1", return_value={
            "code": 200,
            "data": [{
                "url": "https://example.test/song.flac",
                "level": "hires",
                "type": "flac",
                "size": 10,
                "br": 900000,
            }],
        }) as url_mock:
            report = quality_audit.audit_one(
                185668,
                "Hi-Res",
                False,
                "ffprobe",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            )

        self.assertTrue(report.passed)
        self.assertEqual(report.requested_level, "hires")
        url_mock.assert_called_once_with(185668, "hires", {"MUSIC_U": "inline_music_u", "__csrf": "inline_csrf"})

    def test_member_quality_without_real_cookie_is_blocked_before_api(self):
        with patch("tools.quality_audit.name_v1") as name_mock, \
                patch("tools.quality_audit.url_v1") as url_mock:
            report = quality_audit.audit_one(185668, "lossless", False, "ffprobe")

        self.assertFalse(report.passed)
        self.assertEqual(report.checks[0]["name"], "member_cookie_usable")
        name_mock.assert_not_called()
        url_mock.assert_not_called()

    def test_probe_account_blocks_unconfirmed_cookie_before_api_without_leaking_values(self):
        with patch("tools.quality_audit.account_probe", return_value={
            "checked": True,
            "logged_in": False,
            "message": "NetEase account profile was not confirmed",
            "cookie": {
                "source": "argument",
                "has_music_u": True,
                "usable_for_member": True,
                "present_keys": ["MUSIC_U", "__csrf"],
            },
        }) as probe_mock, patch("tools.quality_audit.name_v1") as name_mock, \
                patch("tools.quality_audit.url_v1") as url_mock:
            report = quality_audit.audit_one(
                185668,
                "lossless",
                False,
                "ffprobe",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
                probe_account=True,
            )

        self.assertFalse(report.passed)
        self.assertEqual(report.checks[0]["name"], "netease_account_confirmed")
        probe_mock.assert_called_once_with("MUSIC_U=inline_music_u; __csrf=inline_csrf", None)
        name_mock.assert_not_called()
        url_mock.assert_not_called()

        report_text = json.dumps(asdict(report), ensure_ascii=False)
        self.assertNotIn("inline_music_u", report_text)
        self.assertNotIn("inline_csrf", report_text)

    def test_probe_account_allows_confirmed_cookie(self):
        with patch("tools.quality_audit.account_probe", return_value={
            "checked": True,
            "logged_in": True,
            "message": "NetEase account profile confirmed",
            "profile": {"userId": 1, "nickname": "unit"},
            "cookie": {
                "source": "argument",
                "has_music_u": True,
                "usable_for_member": True,
                "present_keys": ["MUSIC_U", "__csrf"],
            },
        }), patch("tools.quality_audit.name_v1", return_value={
            "songs": [{"id": 185668, "name": "unit song", "ar": []}],
        }) as name_mock, patch("tools.quality_audit.url_v1", return_value={
            "code": 200,
            "data": [{
                "url": "https://example.test/song.flac",
                "level": "lossless",
                "type": "flac",
                "size": 10,
                "br": 900000,
            }],
        }) as url_mock:
            report = quality_audit.audit_one(
                185668,
                "lossless",
                False,
                "ffprobe",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
                probe_account=True,
            )

        self.assertTrue(report.passed)
        self.assertTrue(report.api["account_probe"]["logged_in"])
        name_mock.assert_called_once()
        url_mock.assert_called_once()

    def test_downgraded_api_quality_fails_audit_even_without_download(self):
        with patch("tools.quality_audit.name_v1", return_value={
            "songs": [{"id": 185668, "name": "unit song", "ar": []}],
        }), patch("tools.quality_audit.url_v1", return_value={
            "code": 200,
            "data": [{
                "url": "https://example.test/song.mp3",
                "level": "exhigh",
                "type": "mp3",
                "size": 10,
                "br": 320000,
            }],
        }):
            report = quality_audit.audit_one(
                185668,
                "lossless",
                False,
                "ffprobe",
                cookie="MUSIC_U=inline_music_u; __csrf=inline_csrf",
            )

        self.assertFalse(report.passed)
        self.assertFalse(report.api["quality_satisfied"])
        self.assertTrue(report.api["quality_downgraded"])
        hard_check = next(item for item in report.checks if item["name"] == "api_quality_satisfies_request")
        self.assertFalse(hard_check["passed"])
        self.assertEqual(hard_check["severity"], "error")


if __name__ == "__main__":
    unittest.main()
