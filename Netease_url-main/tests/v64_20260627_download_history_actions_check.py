import sys
from pathlib import Path
from threading import Event


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


client = main.app.test_client()
task_id = "unit-download-task"

main.api_service._remember_download_item({
    "task_id": task_id,
    "music_id": "33894312",
    "quality": "lossless",
    "status": "downloading",
    "progress": 12,
    "created_at": 1710000000,
})
main.api_service.download_task_controls[task_id] = Event()

pause_response = client.post(f"/api/download-task/{task_id}/pause")
if pause_response.status_code != 200:
    fail(f"pause endpoint failed: {pause_response.status_code} {pause_response.get_json()}")
if main.api_service._get_download_history_item(task_id).get("status") != "paused":
    fail("pause endpoint did not update history status")

resume_response = client.post(f"/api/download-task/{task_id}/resume")
if resume_response.status_code != 200:
    fail(f"resume endpoint failed: {resume_response.status_code} {resume_response.get_json()}")
if main.api_service._get_download_history_item(task_id).get("status") != "downloading":
    fail("resume endpoint did not update history status")

show_response = client.post(f"/api/download-task/{task_id}/show")
if show_response.status_code != 409:
    fail("show endpoint should reject unfinished tasks without a file path")

retry_active_response = client.post(f"/api/download-task/{task_id}/retry")
if retry_active_response.status_code != 409:
    fail("retry endpoint should reject active tasks")

for status in ["queued", "metadata"]:
    wait_task_id = f"unit-download-{status}"
    public_item = main.api_service._remember_download_item({
        "task_id": wait_task_id,
        "music_id": "33894312",
        "quality": "lossless",
        "status": status,
        "progress": 0,
        "created_at": 1710000001,
    })
    action = public_item.get("primary_action") or {}
    if action.get("enabled") is not False or action.get("action") != "wait":
        fail(f"{status} task should expose disabled wait action, got {action}")
    pause_wait_response = client.post(f"/api/download-task/{wait_task_id}/pause")
    if pause_wait_response.status_code != 409:
        fail(f"{status} task should reject pause to avoid fake UI actions")

for status in ["failed", "blocked", "downgraded"]:
    retry_task_id = f"unit-download-{status}"
    public_item = main.api_service._remember_download_item({
        "task_id": retry_task_id,
        "music_id": "33894312",
        "quality": "lossless",
        "status": status,
        "progress": 0,
        "created_at": 1710000002,
    })
    action = public_item.get("primary_action") or {}
    if action.get("enabled") is not True or action.get("action") != "retry":
        fail(f"{status} task should expose enabled retry action, got {action}")

main.api_service._release_download_control(task_id)
with main.api_service.download_history_lock:
    for cleanup_id in [
        task_id,
        "unit-download-queued",
        "unit-download-metadata",
        "unit-download-failed",
        "unit-download-blocked",
        "unit-download-downgraded",
    ]:
        main.api_service.download_history.pop(cleanup_id, None)
        if cleanup_id in main.api_service.download_history_order:
            main.api_service.download_history_order.remove(cleanup_id)

print("download history action checks passed")
