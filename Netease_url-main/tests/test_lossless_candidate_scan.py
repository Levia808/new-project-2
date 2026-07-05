import unittest
import json
from unittest.mock import patch

from tools import v2_20260622_lossless_candidate_scan as scan_tool


class LosslessCandidateScanTests(unittest.TestCase):
    def test_scan_summarizes_satisfied_and_downgraded_candidates(self):
        parse_results = {
            1: {
                "success": True,
                "song_id": 1,
                "name": "lossless song",
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "quality_downgraded": False,
                "url_present": True,
            },
            2: {
                "success": True,
                "song_id": 2,
                "name": "downgraded song",
                "requested_level": "lossless",
                "api_level": "exhigh",
                "quality_satisfied": False,
                "quality_downgraded": True,
                "url_present": True,
            },
        }

        with patch.object(scan_tool, "check_network", return_value={"reachable": True}), \
                patch.object(scan_tool, "cookie_status", return_value={"has_music_u": True}), \
                patch.object(scan_tool, "check_parse", side_effect=lambda song_id, level: parse_results[song_id]):
            report = scan_tool.scan([1, 2], "lossless")

        self.assertTrue(report["summary"]["found_usable_candidate"])
        self.assertEqual(report["summary"]["satisfied_song_ids"], [1])
        self.assertEqual(report["summary"]["downgraded_song_ids"], [2])

    def test_scan_normalizes_common_quality_alias(self):
        seen_levels = []

        def fake_parse(song_id, level):
            seen_levels.append(level)
            return {
                "success": True,
                "song_id": song_id,
                "requested_level": level,
                "api_level": level,
                "quality_satisfied": True,
                "quality_downgraded": False,
                "url_present": True,
            }

        with patch.object(scan_tool, "check_network", return_value={"reachable": True}), \
                patch.object(scan_tool, "cookie_status", return_value={"has_music_u": True}), \
                patch.object(scan_tool, "check_parse", side_effect=fake_parse):
            report = scan_tool.scan([1], "SQ")

        self.assertEqual(report["level"], "lossless")
        self.assertEqual(seen_levels, ["lossless"])

    def test_scan_skips_when_network_unreachable(self):
        with patch.object(scan_tool, "check_network", return_value={"reachable": False}), \
                patch.object(scan_tool, "cookie_status", return_value={"has_music_u": True}), \
                patch.object(scan_tool, "check_parse") as parse_mock:
            report = scan_tool.scan([1], "lossless")

        self.assertTrue(report["skipped"])
        self.assertFalse(report["summary"]["found_usable_candidate"])
        parse_mock.assert_not_called()

    def test_scan_passes_inline_cookie_without_leaking_values(self):
        calls = []

        def fake_parse(song_id, level, cookie=None, cookie_file=None):
            calls.append((song_id, level, cookie, cookie_file))
            return {
                "success": True,
                "song_id": song_id,
                "name": f"song {song_id}",
                "requested_level": level,
                "api_level": level,
                "quality_satisfied": True,
                "quality_downgraded": False,
                "url_present": True,
            }

        with patch.object(scan_tool, "check_network", return_value={"reachable": True}), \
                patch.object(scan_tool, "cookie_status", return_value={
                    "source": "argument",
                    "has_music_u": True,
                    "usable_for_member": True,
                    "present_keys": ["MUSIC_U", "__csrf"],
                }) as cookie_status_mock, \
                patch.object(scan_tool, "check_parse", side_effect=fake_parse):
            report = scan_tool.scan(
                [1, 2],
                "lossless",
                "MUSIC_U=inline_music_u; __csrf=inline_csrf",
                "",
            )

        cookie_status_mock.assert_called_once_with("MUSIC_U=inline_music_u; __csrf=inline_csrf", "")
        self.assertEqual(calls, [
            (1, "lossless", "MUSIC_U=inline_music_u; __csrf=inline_csrf", None),
            (2, "lossless", "MUSIC_U=inline_music_u; __csrf=inline_csrf", None),
        ])
        self.assertTrue(report["summary"]["found_usable_candidate"])
        report_text = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("inline_music_u", report_text)
        self.assertNotIn("inline_csrf", report_text)


if __name__ == "__main__":
    unittest.main()
