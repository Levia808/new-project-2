# v1_20260627 YesPlayMusic + Netease URL Migration Baseline

## Scope

This baseline keeps the YesPlayMusic visual shell and non-core UI components, while routing member login, playback URL parsing, download, and decode-related task control through the existing `Netease_url-main` backend.

## Currently Usable Chain

- YesPlayMusic playback URL resolution is wired through `src/api/neteaseUrl.js` and `src/api/track.js`.
- Player fallback behavior is preserved: Netease URL parse failure is surfaced, then existing fallback paths remain available.
- Settings now has a Netease URL core service section for service URL, health check, Cookie/MUSIC_U save/check, ffmpeg capability display, and download task history/control.
- Settings now exposes the migrated Netease URL login chain: existing Cookie reuse check, QR login create/check polling, temporary browser login, manual Cookie/MUSIC_U save, and clear-login-state.
- Successful Netease URL login state is bridged into the YesPlayMusic shell with a local `neteaseUrlLoginMode` marker, so navigation/login guards can treat the migrated backend login as a valid loose login without faking YesPlayMusic's original official-cookie login.
- Successful Netease URL login now also hydrates YesPlayMusic `data.user` and `loginMode` from the backend profile when available, so the existing shell and library views can see a real user profile.
- When the original `MUSIC_U` cookie is absent but `neteaseUrlLoginMode` is present, the shared YesPlayMusic request layer routes a scoped whitelist of compatible NetEase API-style calls to the configured local Netease URL backend. This avoids sending unknown YesPlayMusic APIs to unsupported backend paths.
- The Netease URL backend now includes compatibility routes for YesPlayMusic account/profile and library surfaces: `/user/account`, `/likelist`, `/user/record`, `/album/sublist`, `/artist/sublist`, and `/mv/sublist`, plus `/api/...` aliases where applicable.
- Track list context menu can create backend download tasks for the current configured quality.
- Top navigation now exposes a `下载` page at `/downloads`, containing the migrated service health, Cookie/MUSIC_U login, QR login, browser login, song URL parsing, playback precheck, and download/decode task controls.
- The `下载` page can import the current YesPlayMusic player track, hand a song ID back to the existing YesPlayMusic playback chain, and keep direct backend download creation on the same page.
- The `下载` page keeps download-history fetch failures visible in the page instead of silently rendering an empty task list.
- Electron startup can auto-start the packaged/copied `Netease_url-main` Python backend.
- Electron packaging scripts prepare the Python backend and copy it as an extra resource.
- Backend `/health` reports ffmpeg availability and metadata-write capability so decode/metadata limitations are visible.
- Electron-launched backend runtime files are directed to Electron `userData` via `DOWNLOADS_DIR`, `LOG_FILE`, and `COOKIE_FILE`, avoiding writes to packaged resources.
- Because dependency installation is currently blocked in this environment, a local runnable Electron preview was produced at `dist/v4_20260628_yesplaymusic_netease_url_electron_preview_win/YesPlayMusic-NeteaseURL-v4.exe`. It uses the prepared backend resource and the static runnable preview surface, not the full Vue/Electron production build.

## Verified in This Baseline

- Static chain checks pass for adapter, playback hook, settings hook, download task hook, Electron launcher hook, and packaging hook.
- Static chain checks pass for migrated login hooks: QR login, browser login, login status reuse, Cookie save/check, and Cookie clearing.
- Static chain checks pass for the `/downloads` route and top navigation entry.
- Static downloads-view contract checks pass for current-player import, YesPlayMusic playback handoff, direct download action, and visible history failure state.
- Static request-bridge checks pass for migrated login detection, configured backend routing, object-shaped liked-song requests, and profile hydration from both Settings and Downloads login flows.
- Static backend compatibility checks pass for the source backend and the prepared packaged backend copy, covering the YesPlayMusic account/profile and library compatibility routes above.
- Static chain checks pass for the migrated login bridge used by `isLooseLoggedIn()` and the navbar avatar fallback.
- Backend packaging checks pass for required files and filtered generated artifacts.
- Python syntax check passes for `Netease_url-main/main.py`.

## Known Gaps Before Calling It Fully Delivered

- YesPlayMusic dependencies are not installed in this checkout, so the full Vue/Electron production build has not been verified.
- Network dependency installation was blocked by the approval layer before npm could run, so a proper `electron:build-win` package could not be produced in this turn.
- Offline npm install also failed because the local cache does not contain `@neteaseapireborn/api@4.29.7`; it briefly created `npm-cache-local`, which still needs cleanup because deletion was blocked by the approval layer.
- The v4 Electron preview exe was assembled locally and statically checked, but runtime launch verification was also blocked by the approval layer.
- End-to-end playback with a real song ID through the auto-started backend still needs live verification.
- Cookie/MUSIC_U persistence, QR login, and temporary browser login need live verification in the YesPlayMusic settings page.
- Download task creation, file output, pause/resume/retry/open actions need live verification.
- Windows packaged app startup and backend auto-start from packaged resources need live verification.
- Current checkout has no `node_modules`; full Electron verification requires dependency installation first.

## Next Change Base

All follow-up edits should preserve this baseline and modify only the missing delivery gaps above. The next required step is dependency installation, then Electron runtime verification for login, playback parsing, download/decode tasks, and packaged backend auto-start.
