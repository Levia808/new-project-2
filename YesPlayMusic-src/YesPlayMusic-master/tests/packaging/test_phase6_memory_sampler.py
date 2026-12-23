import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("linux-memory-sampler.py")
spec = importlib.util.spec_from_file_location("aria_linux_memory_sampler", MODULE_PATH)
assert spec and spec.loader
sampler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sampler)


class LinuxMemorySamplerTests(unittest.TestCase):
    def test_gui_environment_discards_profile_and_auth_variables(self):
        with tempfile.TemporaryDirectory() as temporary:
            environment = sampler.isolated_environment(Path(temporary), {
                "DISPLAY": ":0", "APPDATA": "C:\\user\\profile",
                "USERPROFILE": "C:\\user", "ARIA_AUTH_TOKEN": "secret",
            })
        self.assertEqual(environment["DISPLAY"], ":0")
        self.assertNotIn("APPDATA", environment)
        self.assertNotIn("USERPROFILE", environment)
        self.assertNotIn("ARIA_AUTH_TOKEN", environment)
        self.assertIn(temporary, environment["HOME"])
        self.assertIn(temporary, environment["XDG_CONFIG_HOME"])

    def test_direct_gui_sampler_entrypoint_is_fail_closed(self):
        with self.assertRaises(SystemExit) as stopped:
            sampler.main()
        self.assertIn("BLOCKED: legacy host-session GUI sampling is disabled", str(stopped.exception))

    def test_proc_stat_parsing_handles_parentheses_in_process_name(self):
        fields = ["S", "123", "101", "98"] + ["0"] * 7 + ["12", "34"]
        with tempfile.TemporaryDirectory() as temporary:
            stat_path = Path(temporary) / "stat"
            stat_path.write_text(f"101 (aria (helper)) {' '.join(fields)}\n", encoding="utf-8")
            self.assertEqual(sampler.read_stat(stat_path), (123, 46, "S", 98))

    def test_cleanup_distinguishes_live_session_members_from_zombies(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc = Path(temporary)
            for pid, state, session in [(101, "S", 100), (102, "Z", 100), (103, "S", 103)]:
                entry = proc / str(pid)
                entry.mkdir()
                fields = [state, "1", str(pid), str(session)] + ["0"] * 10
                (entry / "stat").write_text(f"{pid} (child) {' '.join(fields)}\n", encoding="utf-8")
            self.assertEqual(sampler.live_session_pids(100, proc), [101])

    def test_smaps_rollup_keeps_separate_shared_and_private_fields(self):
        with tempfile.TemporaryDirectory() as temporary:
            smaps_path = Path(temporary) / "smaps_rollup"
            smaps_path.write_text(
                "Rss: 200 kB\nPss: 150 kB\nPrivate_Clean: 40 kB\n"
                "Private_Dirty: 60 kB\nShared_Clean: 100 kB\n",
                encoding="utf-8",
            )
            values = sampler.read_smaps(smaps_path)
        self.assertEqual(values["Pss"], 150)
        self.assertEqual(values["Private_Clean"] + values["Private_Dirty"], 100)
        self.assertEqual(values["Shared_Clean"], 100)

    def test_process_role_mapping_uses_cdp_types_and_python_identity(self):
        cases = {
            "Browser": "electron-main",
            "Renderer": "renderer",
            "GPU": "gpu-process",
            "Network Service": "network-service",
            "Utility": "utility-process",
        }
        for cdp_type, expected in cases.items():
            with self.subTest(cdp_type=cdp_type):
                self.assertEqual(sampler.classify(200, 100, "aria", [], cdp_type), expected)
        self.assertEqual(sampler.classify(200, 100, "python3", ["/opt/runtime/bin/python3"]), "python-runtime")

    def test_summary_reports_percentiles_without_additive_tree_rss(self):
        samples = [
            {"pss_kib": value, "private_kib": value // 2, "cpu_percent_one_core": value / 10,
             "by_kind_pss_kib": {"renderer": value}}
            for value in range(1, 21)
        ]
        summary = sampler.summarize(samples, 20)
        self.assertEqual(summary["sample_count"], 20)
        self.assertEqual(summary["pss_kib"]["p95"], 19.0)
        self.assertEqual(summary["pss_by_process_kind_kib"]["renderer"]["peak"], 20.0)
        self.assertIn("intentionally omitted", summary["rss_tree_total"])


if __name__ == "__main__":
    unittest.main()
