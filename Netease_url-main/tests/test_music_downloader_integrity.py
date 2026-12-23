import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from music_downloader import MusicDownloader, MusicInfo


class FakeResponse:
    def __init__(self, chunks, headers=None, status_code=200):
        self.chunks = chunks
        self.headers = headers or {}
        self.status_code = status_code
        self.closed = False

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):
        yield from self.chunks

    def close(self):
        self.closed = True


class StreamingDownloadIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.download_dir = Path(self.temp_dir.name)
        self.downloader = MusicDownloader(download_dir=self.temp_dir.name)
        self.info = MusicInfo(
            id=42,
            name="synthetic track",
            artists="synthetic artist",
            album="synthetic album",
            pic_url="",
            duration=1,
            track_number=1,
            download_url="https://media.invalid/signed?token=synthetic",
            file_type="mp3",
            file_size=8,
            quality="standard",
        )

    def assert_no_partial_files(self):
        self.assertEqual(list(self.download_dir.glob("*.part.*")), [])
        self.assertEqual(list(self.download_dir.glob(".*.part.*")), [])

    def test_stream_is_committed_atomically_and_only_then_reports_complete(self):
        response = FakeResponse([b"1234", b"5678"], {"Content-Length": "8"})
        progress = []
        target = self.downloader._build_file_path(self.info)

        def write_metadata(temp_path, _music_info):
            self.assertTrue(temp_path.exists())
            self.assertTrue(temp_path.name.endswith(".mp3"))
            self.assertFalse(target.exists())
            return True

        with patch("music_downloader.requests.get", return_value=response), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg", side_effect=write_metadata), \
                patch("music_downloader.time.monotonic", side_effect=[100.0, 100.3, 100.6, 100.9]):
            result = self.downloader.download_music_file(
                self.info.id, self.info.quality, music_info=self.info, progress_callback=progress.append
            )

        self.assertTrue(result.success, result.error_message)
        self.assertEqual(Path(result.file_path), target)
        self.assertEqual(target.read_bytes(), b"12345678")
        self.assertEqual([item["completed"] for item in progress], [False, False, True])
        self.assertTrue(response.closed)
        self.assert_no_partial_files()

    def test_short_response_does_not_publish_a_completed_file(self):
        response = FakeResponse([b"12345678"], {"Content-Length": "9"})
        target = self.downloader._build_file_path(self.info)
        with patch("music_downloader.requests.get", return_value=response), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg") as metadata:
            result = self.downloader.download_music_file(self.info.id, music_info=self.info)

        self.assertFalse(result.success)
        self.assertIn("8/9", result.error_message)
        self.assertFalse(target.exists())
        metadata.assert_not_called()
        self.assertTrue(response.closed)
        self.assert_no_partial_files()

    def test_partial_content_response_is_rejected_without_publishing_file(self):
        response = FakeResponse(
            [b"12345678"],
            {"Content-Length": "8", "Content-Range": "bytes 0-7/16"},
            status_code=206,
        )
        target = self.downloader._build_file_path(self.info)
        with patch("music_downloader.requests.get", return_value=response), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg") as metadata:
            result = self.downloader.download_music_file(self.info.id, music_info=self.info)

        self.assertFalse(result.success)
        self.assertIn("部分内容", result.error_message)
        self.assertFalse(target.exists())
        metadata.assert_not_called()
        self.assertTrue(response.closed)
        self.assert_no_partial_files()

    def test_interrupted_stream_cleans_up_and_redacts_exception_details(self):
        response = FakeResponse([])
        def interrupted(chunk_size):
            yield b"partial"
            raise requests.ConnectionError("https://media.invalid/?token=must-not-escape")
        response.iter_content = interrupted
        target = self.downloader._build_file_path(self.info)
        with patch("music_downloader.requests.get", return_value=response), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg") as metadata:
            result = self.downloader.download_music_file(self.info.id, music_info=self.info)

        self.assertFalse(result.success)
        self.assertIn("ConnectionError", result.error_message)
        self.assertNotIn("must-not-escape", result.error_message)
        self.assertFalse(target.exists())
        metadata.assert_not_called()
        self.assertTrue(response.closed)
        self.assert_no_partial_files()

    def test_cover_request_error_does_not_log_signed_url(self):
        self.info.pic_url = "https://cover.invalid/image?token=synthetic-cover-secret"
        media_file = self.download_dir / "synthetic.mp3"
        media_file.write_bytes(b"audio")
        with patch("music_downloader.requests.get", side_effect=requests.ConnectionError(self.info.pic_url)), \
                patch("music_downloader.shutil.which", return_value=None), \
                patch("sys.stdout") as stdout:
            downloader = MusicDownloader(download_dir=self.temp_dir.name)
            downloader.ffmpeg_path = "/nonexistent/ffmpeg"
            with patch("builtins.print") as print_mock:
                downloader._write_metadata_with_ffmpeg(media_file, self.info)

        output = " ".join(str(call) for call in print_mock.call_args_list)
        self.assertIn("ConnectionError", output)
        self.assertNotIn("synthetic-cover-secret", output)

    def test_encoded_transfer_uses_unencoded_api_size_not_wire_length(self):
        response = FakeResponse(
            [b"1234", b"5678"],
            {"Content-Length": "2", "Content-Encoding": "gzip"},
        )
        with patch("music_downloader.requests.get", return_value=response), \
                patch.object(self.downloader, "_write_metadata_with_ffmpeg", return_value=True):
            result = self.downloader.download_music_file(self.info.id, music_info=self.info)

        self.assertTrue(result.success, result.error_message)
        self.assertEqual(Path(result.file_path).read_bytes(), b"12345678")
        self.assertTrue(response.closed)
        self.assert_no_partial_files()


if __name__ == "__main__":
    unittest.main()