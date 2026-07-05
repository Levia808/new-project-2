import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main
from music_downloader import DownloadResult
from music_downloader import MusicDownloader, MusicInfo


def fail(message):
    raise SystemExit(message)


with tempfile.TemporaryDirectory() as tmp:
    download_root = Path(tmp) / "downloads"
    original_downloads_path = main.api_service.downloads_path
    original_downloader_dir = main.api_service.downloader.download_dir
    original_history_path_method = main.api_service._download_history_path
    main.api_service.downloads_path = download_root
    main.api_service.downloader.download_dir = download_root
    main.api_service._download_history_path = lambda: Path(tmp) / "runtime" / "config" / "download_history.json"
    download_root.mkdir(parents=True, exist_ok=True)

    try:
        missing_task_id = "unit-completed-missing-file"
        public_missing = main.api_service._remember_download_item({
            "task_id": missing_task_id,
            "music_id": "33894312",
            "quality": "lossless",
            "status": "completed",
            "file_path": str(download_root / "missing.mp3"),
            "saved_size": 1024,
            "current_size": 1024,
            "progress": 100,
        })
        if public_missing.get("status") != "failed":
            fail(f"missing completed file should be reported as failed, got {public_missing}")
        if (public_missing.get("primary_action") or {}).get("action") != "retry":
            fail(f"missing completed file should expose retry action, got {public_missing.get('primary_action')}")

        existing_path = download_root / "existing.mp3"
        existing_path.write_bytes(b"1234")
        existing_task_id = "unit-completed-existing-file"
        public_existing = main.api_service._remember_download_item({
            "task_id": existing_task_id,
            "music_id": "33894312",
            "quality": "lossless",
            "status": "completed",
            "file_path": str(existing_path),
            "saved_size": 4,
            "current_size": 4,
            "progress": 100,
        })
        if public_existing.get("status") != "completed":
            fail(f"existing completed file should stay completed, got {public_existing}")
        if (public_existing.get("primary_action") or {}).get("action") != "show":
            fail(f"existing completed file should expose show action, got {public_existing.get('primary_action')}")

        downloader = MusicDownloader(download_dir=str(download_root))
        music_info = MusicInfo(
            id=1,
            name="unit",
            artists="artist",
            album="album",
            pic_url="",
            duration=1,
            track_number=1,
            download_url="https://example.invalid/unit.mp3",
            file_type="mp3",
            file_size=100,
            quality="lossless",
        )
        partial_path = downloader._build_file_path(music_info)
        partial_path.write_bytes(b"1")
        if downloader._is_complete_existing_file(partial_path, music_info.file_size):
            fail("partial existing file must not be treated as complete")

        opened = []
        original_open = main.api_service._open_path_in_file_manager
        main.api_service._open_path_in_file_manager = lambda path, select=False: opened.append((Path(path), select))

        try:
            client = main.app.test_client()
            open_dir_response = client.post("/api/download-directory/open")
            if open_dir_response.status_code != 200:
                fail(f"download directory open failed: {open_dir_response.status_code} {open_dir_response.get_json()}")
            if not opened or opened[-1][0].resolve() != download_root.resolve() or opened[-1][1] is not False:
                fail(f"download directory open used wrong path: {opened}")

            original_download = main.api_service.downloader.download_music_file

            def fake_download(*args, **kwargs):
                written = download_root / "artist - mocked [lossless].mp3"
                written.write_bytes(b"real audio bytes")
                return DownloadResult(
                    success=True,
                    file_path=str(written),
                    file_size=written.stat().st_size,
                    music_info=kwargs.get("music_info"),
                )

            main.api_service.downloader.download_music_file = fake_download
            task_id = "unit-run-download-task"
            main._run_download_task(task_id, music_info, "lossless")
            task = main.api_service._get_download_history_item(task_id)
            if task.get("status") != "completed":
                fail(f"mock download task should complete with a real file, got {task}")
            if not Path(task.get("file_path", "")).exists():
                fail(f"mock download completed but file does not exist: {task}")

            opened.clear()
            show_response = client.post(f"/api/download-task/{task_id}/show")
            if show_response.status_code != 200:
                fail(f"show completed file failed: {show_response.status_code} {show_response.get_json()}")
            if not opened or opened[-1][0].resolve() != Path(task["file_path"]).resolve() or opened[-1][1] is not True:
                fail(f"show completed file used wrong path: {opened}")

            special_path = download_root / "artist name - spaced file [lossless].mp3"
            special_path.write_bytes(b"special audio bytes")
            special_task_id = "unit-completed-special-file"
            main.api_service._remember_download_item({
                "task_id": special_task_id,
                "music_id": "33894312",
                "quality": "lossless",
                "status": "completed",
                "file_path": str(special_path),
                "saved_size": special_path.stat().st_size,
                "current_size": special_path.stat().st_size,
                "progress": 100,
            })
            opened.clear()
            special_response = client.post(f"/api/download-task/{special_task_id}/show")
            special_json = special_response.get_json() or {}
            if special_response.status_code != 200:
                fail(f"show special path file failed: {special_response.status_code} {special_json}")
            special_data = special_json.get("data") or {}
            if not opened or opened[-1][0].resolve() != special_path.resolve() or opened[-1][1] is not True:
                fail(f"show special path used wrong path: {opened}")
            if special_data.get("file_path") != str(special_path.resolve()):
                fail(f"show response did not return exact file path: {special_data}")
            if special_data.get("directory") != str(download_root.resolve()) or special_data.get("selected") is not True:
                fail(f"show response did not return directory/selected metadata: {special_data}")

            history_path = main.api_service._download_history_path()
            if not history_path.exists():
                fail("download history should be persisted after remembering completed files")
            with main.api_service.download_history_lock:
                main.api_service.download_history.clear()
                main.api_service.download_history_order.clear()
            main.api_service._load_download_history()
            restored = main.api_service._get_download_history_item(special_task_id)
            if not restored or Path(restored.get("file_path", "")).resolve() != special_path.resolve():
                fail(f"persisted download history did not restore file path: {restored}")
            opened.clear()
            restored_response = client.post(f"/api/download-task/{special_task_id}/show")
            if restored_response.status_code != 200:
                fail(f"show restored completed file failed: {restored_response.status_code} {restored_response.get_json()}")
            if not opened or opened[-1][0].resolve() != special_path.resolve() or opened[-1][1] is not True:
                fail(f"show restored completed file used wrong path: {opened}")
        finally:
            main.api_service._open_path_in_file_manager = original_open
            if "original_download" in locals():
                main.api_service.downloader.download_music_file = original_download

        original_platform = main.sys.platform
        original_popen = main.subprocess.Popen
        original_shell_select = main.api_service._select_path_in_windows_explorer
        popen_calls = []
        try:
            main.sys.platform = "win32"
            main.subprocess.Popen = lambda args, **kwargs: popen_calls.append((args, kwargs))
            selected_paths = []
            main.api_service._select_path_in_windows_explorer = lambda path: selected_paths.append(Path(path)) or True
            windows_path = download_root / "window select file.mp3"
            windows_path.write_bytes(b"windows audio bytes")
            main.api_service._open_path_in_file_manager(windows_path, select=True)
            if not selected_paths or selected_paths[-1].resolve() != windows_path.resolve():
                fail(f"Windows Shell file reveal did not receive the selected file: {selected_paths}")
            if popen_calls:
                fail(f"Windows Shell file reveal should not fall back to Explorer on success: {popen_calls}")

            main.api_service._select_path_in_windows_explorer = lambda path: False
            main.api_service._open_path_in_file_manager(windows_path, select=True)
            expected_select_command = f'explorer.exe /select,"{windows_path.resolve()}"'
            if not popen_calls or popen_calls[-1] != (expected_select_command, {"shell": False}):
                fail(f"Windows Explorer fallback command was not quoted correctly: {popen_calls}")
        finally:
            main.sys.platform = original_platform
            main.subprocess.Popen = original_popen
            main.api_service._select_path_in_windows_explorer = original_shell_select
    finally:
        with main.api_service.download_history_lock:
            for cleanup_id in [
                "unit-completed-missing-file",
                "unit-completed-existing-file",
                "unit-run-download-task",
                "unit-completed-special-file",
            ]:
                main.api_service.download_history.pop(cleanup_id, None)
                if cleanup_id in main.api_service.download_history_order:
                    main.api_service.download_history_order.remove(cleanup_id)
        main.api_service.downloads_path = original_downloads_path
        main.api_service.downloader.download_dir = original_downloader_dir
        main.api_service._download_history_path = original_history_path_method

print("download file integrity checks passed")
