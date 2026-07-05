# v1_20260705 Directory Cleanup Manifest

## Goal

Keep the maintainable source tree small and clear while preserving the current acceptance runtime folder:

- `YesPlayMusic-src/YesPlayMusic-master/dist/win-unpacked`

## Keep

- `Netease_url-main/main.py`
- `Netease_url-main/music_api.py`
- `Netease_url-main/music_downloader.py`
- `Netease_url-main/qr_login.py`
- `Netease_url-main/assets/`
- `Netease_url-main/templates/`
- `Netease_url-main/scripts/`
- `Netease_url-main/tools/`
- `Netease_url-main/tests/`
- `Netease_url-main/docs/`
- `YesPlayMusic-src/YesPlayMusic-master/src/`
- `YesPlayMusic-src/YesPlayMusic-master/public/`
- `YesPlayMusic-src/YesPlayMusic-master/images/`
- `YesPlayMusic-src/YesPlayMusic-master/scripts/`
- `YesPlayMusic-src/YesPlayMusic-master/tests/`
- `YesPlayMusic-src/YesPlayMusic-master/build/icons/`
- `YesPlayMusic-src/YesPlayMusic-master/build/netease-url-backend/`
- `YesPlayMusic-src/YesPlayMusic-master/dist/win-unpacked/`
- package/config files such as `package.json`, lockfiles, `vue.config.js`, `babel.config.js`, and Docker/devenv files.

## Remove As Historical Software Or Generated Work

- `YesPlayMusic-src/YesPlayMusic-master/app_v*/`
- `YesPlayMusic-src/YesPlayMusic-master/app.v*.asar`
- `YesPlayMusic-src/YesPlayMusic-master/.codex_asar*/`
- `YesPlayMusic-src/YesPlayMusic-master/codex_asar_unpack*/`
- `YesPlayMusic-src/YesPlayMusic-master/codex_renderer_build*/`
- `YesPlayMusic-src/YesPlayMusic-master/codex-titlebar-build*/`
- `YesPlayMusic-src/YesPlayMusic-master/tmp_*/`
- `YesPlayMusic-src/YesPlayMusic-master/build/v*/`
- `YesPlayMusic-src/YesPlayMusic-master/runtime/v*/`
- root `.codex_pycache*/`, `.playwright-mcp/`, and `tmp_*/`
- old `dist_electron/` packaged output.

## Left On Disk Unless Explicitly Requested

- root zip files
- root visual verification screenshots
- design HTML files

These are ignored by git but were not deleted in this cleanup pass because they can still be useful as design or source-reference artifacts.

## Do Not Git-Track

- `node_modules/`
- Python `.venv/`
- runtime downloads/logs
- Cookie files and member config files
- packaged app outputs under `dist/` and `dist_electron/`

## Acceptance Folder Rule

After each user acceptance build, synchronize the delivered unpacked Windows app into:

`YesPlayMusic-src/YesPlayMusic-master/dist/win-unpacked`

This folder is intentionally kept on disk but ignored by git because it is a generated packaged runtime.
