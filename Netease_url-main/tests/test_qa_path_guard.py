import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qa_path_guard import confine_qa_path

class QaPathGuardTests(unittest.TestCase):
    def test_production_mode_preserves_existing_path_semantics(self):
        old_mode = os.environ.pop("ARIA_QA_MODE", None)
        try:
            self.assertEqual(confine_qa_path("~/Downloads", "downloads"), Path("~/Downloads").expanduser())
        finally:
            if old_mode is not None:
                os.environ["ARIA_QA_MODE"] = old_mode

    def test_qa_mode_allows_paths_under_run_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            old = {key: os.environ.get(key) for key in ("ARIA_QA_MODE", "ARIA_QA_ROOT")}
            os.environ["ARIA_QA_MODE"] = "1"
            os.environ["ARIA_QA_ROOT"] = str(root)
            try:
                self.assertEqual(confine_qa_path(root / "downloads" / "nested", "downloads"), root / "downloads" / "nested")
                self.assertEqual(confine_qa_path("downloads", "downloads"), root / "downloads")
            finally:
                for key, value in old.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value

    def test_qa_mode_rejects_external_and_symlink_escape_paths(self):
        with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryDirectory() as outside:
            root = Path(temporary).resolve()
            old = {key: os.environ.get(key) for key in ("ARIA_QA_MODE", "ARIA_QA_ROOT")}
            os.environ["ARIA_QA_MODE"] = "1"
            os.environ["ARIA_QA_ROOT"] = str(root)
            link = root / "escape"
            try:
                with self.assertRaisesRegex(ValueError, "inside the current QA run"):
                    confine_qa_path(Path(outside) / "downloads", "downloads")
                try:
                    link.symlink_to(Path(outside), target_is_directory=True)
                except (OSError, NotImplementedError) as error:
                    self.skipTest(f"symlink creation unavailable: {error}")
                with self.assertRaisesRegex(ValueError, "symbolic link"):
                    confine_qa_path(link / "downloads", "downloads")
            finally:
                for key, value in old.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value


if __name__ == "__main__":
    unittest.main()
