import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qr_login import QRLoginClient


class QRLoginClientTests(unittest.TestCase):
    def test_write_cookie_creates_parent_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            client = QRLoginClient(cookie_file=str(cookie_file))

            result = client._write_cookie("MUSIC_U=unit_music_u; __csrf=unit_csrf")

            self.assertTrue(result)
            self.assertTrue(cookie_file.exists())
            self.assertIn("MUSIC_U=unit_music_u", cookie_file.read_text(encoding="utf-8"))

    def test_save_cookie_keeps_file_when_required_cookie_is_present(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "runtime" / "config" / "cookie.txt"
            client = QRLoginClient(cookie_file=str(cookie_file))

            with patch.object(client, "_backup_cookie") as backup_mock:
                result = client.save_cookie("MUSIC_U=unit_music_u; __csrf=unit_csrf")

            self.assertTrue(result)
            backup_mock.assert_not_called()
            self.assertIn("MUSIC_U=unit_music_u", cookie_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
