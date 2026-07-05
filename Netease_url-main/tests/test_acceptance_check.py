import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock
from unittest.mock import patch

from tools import v1_20260622_acceptance_check as acceptance


class AcceptanceCheckTests(unittest.TestCase):
    def test_command_text_redacts_inline_cookie(self):
        text = acceptance.command_text([
            "python",
            "tools/parse_self_check.py",
            "--cookie",
            "MUSIC_U=secret_music_u; __csrf=secret_csrf",
            "--level",
            "lossless",
        ])

        self.assertIn("--cookie <redacted>", text)
        self.assertNotIn("secret_music_u", text)
        self.assertNotIn("secret_csrf", text)

    def test_run_command_redacts_sensitive_output(self):
        completed = subprocess.CompletedProcess(
            args=["python"],
            returncode=1,
            stdout="Cookie MUSIC_U=secret_music_u; __csrf=secret_csrf url https://example.test/song.flac",
            stderr="NMTID=secret_nmtid https://example.test/error",
        )

        with patch("tools.v1_20260622_acceptance_check.subprocess.run", return_value=completed):
            result = acceptance.run_command("unit", ["python"], 10)

        text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("secret_music_u", text)
        self.assertNotIn("secret_csrf", text)
        self.assertNotIn("secret_nmtid", text)
        self.assertNotIn("https://example.test/song.flac", text)
        self.assertIn("MUSIC_U=<redacted>", text)
        self.assertIn("<url_redacted>", text)

    def test_self_check_command_passes_inline_cookie_and_cookie_file(self):
        args = Mock(
            song_id="185668",
            level="lossless",
            cookie="MUSIC_U=secret_music_u; __csrf=secret_csrf",
            cookie_file="runtime/config/member-cookie.txt",
            qr_login=False,
            qr_timeout=180,
            browser_login=False,
        )

        command = acceptance.build_self_check_command("python.exe", args, Path("runtime/reports/self_check.json"))

        self.assertIn("--cookie", command)
        self.assertIn("MUSIC_U=secret_music_u; __csrf=secret_csrf", command)
        self.assertIn("--cookie-file", command)
        self.assertIn("runtime/config/member-cookie.txt", command)
        self.assertIn("--probe-account", command)
        self.assertNotIn("secret_music_u", acceptance.command_text(command))

    def test_self_check_command_passes_browser_login_options(self):
        args = Mock(
            song_id="33894312",
            level="lossless",
            cookie=None,
            cookie_file=None,
            qr_login=False,
            qr_timeout=180,
            browser_login=True,
            browser_timeout=240,
            browser_executable="C:/Program Files/Google/Chrome/Application/chrome.exe",
            browser_url="https://music.163.com/#/login",
        )

        command = acceptance.build_self_check_command("python.exe", args, Path("runtime/reports/self_check.json"))

        self.assertIn("--browser-login", command)
        self.assertIn("--browser-timeout", command)
        self.assertIn("240", command)
        self.assertIn("--browser-executable", command)
        self.assertIn("C:/Program Files/Google/Chrome/Application/chrome.exe", command)
        self.assertIn("--browser-url", command)
        self.assertIn("https://music.163.com/#/login", command)

    def test_self_check_command_passes_fallback_song_ids(self):
        args = Mock(
            song_id="33894312",
            level="lossless",
            fallback_song_ids="185668,33894312",
            cookie=None,
            cookie_file=None,
            qr_login=False,
            qr_timeout=180,
            browser_login=False,
        )

        command = acceptance.build_self_check_command("python.exe", args, Path("runtime/reports/self_check.json"))

        self.assertIn("--fallback-song-ids", command)
        self.assertIn("185668,33894312", command)

    def test_summary_accepts_inline_cookie_self_check_as_existing_login(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "cookie_before": {"source": "argument", "has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"source": "argument", "has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)

        self.assertTrue(summary["complete"])
        self.assertTrue(summary["existing_cookie_proven"])

    def test_summary_uses_effective_parse_when_fallback_proves_quality(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "cookie_before": {"source": "file", "has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "song_id": 33894312,
                "requested_level": "lossless",
                "api_level": "standard",
                "quality_satisfied": False,
                "quality_downgraded": True,
                "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
            },
            "effective_parse": {
                "success": True,
                "song_id": 185668,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "quality_downgraded": False,
                "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)
        diagnostics = acceptance.build_diagnostics(self_check, summary, checks)

        self.assertTrue(summary["complete"])
        self.assertTrue(summary["high_quality_proven"])
        self.assertEqual(diagnostics["song_id"], 185668)
        self.assertFalse(diagnostics["quality_downgraded"])

    def test_summary_accepts_browser_login_self_check_as_real_login(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "browser_login": {"success": True, "method": "browser_cookie"},
            "cookie_after": {"has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks, browser_login_requested=True)

        self.assertTrue(summary["complete"])
        self.assertTrue(summary["login_proven"])
        self.assertTrue(summary["browser_login_proven"])
        self.assertFalse(summary["existing_cookie_proven"])

    def test_summary_rejects_unconfirmed_cookie_even_when_music_u_is_present(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {
                "checked": True,
                "logged_in": False,
                "error_code": "NETEASE_ACCOUNT_UNCONFIRMED",
                "message": "current Cookie was not confirmed by NetEase",
            },
            "cookie_before": {"source": "argument", "has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"source": "argument", "has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)
        diagnostics = acceptance.build_diagnostics(self_check, summary, checks)
        next_actions = acceptance.build_next_actions(summary, diagnostics)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["login_proven"])
        self.assertEqual(diagnostics["account_probe_error_code"], "NETEASE_ACCOUNT_UNCONFIRMED")
        self.assertTrue(any("--browser-login" in action for action in next_actions))
        self.assertTrue(any("--qr-login" in action for action in next_actions))
        self.assertTrue(any("MUSIC_U" in action for action in next_actions))

    def test_summary_blocks_completion_without_real_login(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "parse": {"success": True, "cookie_used": {"has_music_u": False}},
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["login_proven"])
        self.assertTrue(summary["player_proven"])
        self.assertTrue(summary["packaging_proven"])
        self.assertIn("Real NetEase login is not proven", summary["blocker"])

    def test_summary_does_not_prove_member_parse_when_quality_is_not_satisfied(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "cookie_before": {"source": "file", "has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "exhigh",
                "quality_satisfied": False,
                "quality_downgraded": True,
                "cookie_used": {"source": "file", "has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertTrue(summary["login_proven"])
        self.assertFalse(summary["parse_proven"])
        self.assertFalse(summary["high_quality_proven"])

    def test_diagnostics_and_next_actions_explain_missing_member_cookie(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "netease_parse_download_self_check", "success": False},
        ]
        self_check = {
            "network": {"reachable": True, "network_blocked": False},
            "cookie_before": {
                "cookie_file": "runtime/config/cookie.txt",
                "configured": False,
                "has_music_u": False,
                "usable_for_member": False,
                "placeholder_cookie": False,
            },
            "parse": {
                "success": True,
                "song_id": 33894312,
                "requested_level": "lossless",
                "api_level": "exhigh",
                "quality_satisfied": False,
                "quality_downgraded": True,
                "url_present": True,
                "cookie_used": {"has_music_u": False, "usable_for_member": False},
            },
            "download": {"success": False, "reason": "parse did not complete successfully at the requested quality"},
        }

        summary = acceptance.build_summary(False, self_check, checks)
        diagnostics = acceptance.build_diagnostics(self_check, summary, checks)
        next_actions = acceptance.build_next_actions(summary, diagnostics)

        self.assertFalse(diagnostics["cookie_has_music_u"])
        self.assertEqual(diagnostics["requested_level"], "lossless")
        self.assertEqual(diagnostics["api_level"], "exhigh")
        self.assertTrue(diagnostics["quality_downgraded"])
        self.assertEqual(diagnostics["failed_checks"], ["netease_parse_download_self_check"])
        self.assertTrue(any("--browser-login" in action for action in next_actions))
        self.assertTrue(any("--qr-login" in action or "MUSIC_U" in action for action in next_actions))
        self.assertTrue(any("exhigh" in action for action in next_actions))
        self.assertTrue(any("v2_20260622_lossless_candidate_scan.py" in action for action in next_actions))
        self.assertTrue(any("--level lossless" in action for action in next_actions))
        self.assertEqual(json.loads(json.dumps(next_actions, ensure_ascii=True)), next_actions)
        self.assertTrue(all(action.isascii() for action in next_actions))

    def test_summary_requires_player_packaging_and_performance_proof(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertTrue(summary["complete"])
        self.assertTrue(summary["login_proven"])
        self.assertTrue(summary["parse_proven"])
        self.assertTrue(summary["high_quality_proven"])
        self.assertTrue(summary["download_proven"])
        self.assertTrue(summary["player_proven"])
        self.assertTrue(summary["ui_quality_proven"])
        self.assertTrue(summary["documentation_proven"])
        self.assertTrue(summary["packaging_proven"])
        self.assertTrue(summary["performance_proven"])
        self.assertNotIn("blockers", summary)

    def test_summary_accepts_existing_real_cookie_proof(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "cookie_before": {"has_music_u": True, "usable_for_member": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True, "usable_for_member": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)

        self.assertTrue(summary["complete"])
        self.assertTrue(summary["login_proven"])
        self.assertFalse(summary["qr_login_proven"])
        self.assertTrue(summary["existing_cookie_proven"])

    def test_summary_rejects_placeholder_cookie_as_login_proof(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "cookie_before": {"has_music_u": True, "placeholder_cookie": True, "usable_for_member": False},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True, "placeholder_cookie": True, "usable_for_member": False},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(False, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["login_proven"])
        self.assertIn("test placeholder", summary["blocker"])

    def test_summary_blocks_completion_for_standard_quality_even_after_login(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "standard",
                "api_level": "standard",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertTrue(summary["login_proven"])
        self.assertTrue(summary["parse_proven"])
        self.assertFalse(summary["high_quality_proven"])
        self.assertIn("Member high-quality parsing is not proven", summary["blocker"])

    def test_summary_blocks_completion_when_lossless_is_downgraded_to_exhigh(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "exhigh",
                "quality_satisfied": False,
                "quality_downgraded": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["high_quality_proven"])
        self.assertIn("quality_satisfied", summary["blocker"])

    def test_summary_blocks_completion_without_ui_quality_gate(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": False},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["ui_quality_proven"])
        self.assertTrue(any("UI quality" in item for item in summary["blockers"]))
        self.assertTrue(any("Failed checks: ui_quality" in item for item in summary["blockers"]))

    def test_summary_reports_download_and_performance_blockers(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": True},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": False},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": False},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": False},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["download_proven"])
        self.assertFalse(summary["performance_proven"])
        self.assertTrue(any("Download is not proven" in item for item in summary["blockers"]))
        self.assertTrue(any("Performance budget" in item for item in summary["blockers"]))
        self.assertTrue(any("performance_budget" in item for item in summary["blockers"]))

    def test_summary_blocks_completion_without_documentation_gate(self):
        checks = [
            {"name": "frontend_logic", "success": True},
            {"name": "ui_quality", "success": True},
            {"name": "documentation", "success": False},
            {"name": "electron_packaging", "success": True},
            {"name": "electron_dist_dir", "success": True},
            {"name": "performance_budget", "success": True},
            {"name": "packaged_python_imports", "success": True},
            {"name": "netease_parse_download_self_check", "success": True},
        ]
        self_check = {
            "account_probe": {"checked": True, "logged_in": True},
            "qr_login": {"success": True},
            "cookie_after": {"has_music_u": True},
            "parse": {
                "success": True,
                "requested_level": "lossless",
                "api_level": "lossless",
                "quality_satisfied": True,
                "cookie_used": {"has_music_u": True},
            },
            "download": {"success": True},
        }

        summary = acceptance.build_summary(True, self_check, checks)

        self.assertFalse(summary["complete"])
        self.assertFalse(summary["documentation_proven"])
        self.assertTrue(any("Documentation is not proven" in item for item in summary["blockers"]))


if __name__ == "__main__":
    unittest.main()
