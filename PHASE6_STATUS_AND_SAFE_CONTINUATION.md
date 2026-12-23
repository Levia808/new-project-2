# Aria Phase 6 — Current Status and Safe Continuation

Date: 2026-12-05. Status: **BLOCKED — no Phase 6 artifact is approved for release.** This note records the present evidence boundary, not a claim of Phase 6 completion.

## Verified without opening runtime state

- The preserved Phase 5 DEB SHA-256 is `cea978b2e09fe78d31d975898b090e5808f5a4f6cbd7adba14ef46f62e7b6e6c` (140,666,278 bytes).
- The preserved Phase 5 AppImage SHA-256 is `313eb738b28a2db8805e6f34028b2da1133b01d2f7e5d3aa07c2021da53cc431` (213,277,173 bytes).
- The preserved Phase 5 source archive SHA-256 is `a62e3892b861e09f7d46cb7bfaacfaeab12ea1f3147058cd010344bd0f971f20`.
- The package-input allowlist tests pass for synthetic fixtures (3 PASS, 1 symlink test skipped because this Windows policy denied creating the link). The Phase 6 release-gate unit suite passes for synthetic cases (9 tests). These do not validate an application package or OS isolation.
- The historical-feature inventory is source-based. It does not establish the behavior of the previously installed Windows build; login, account restore, quality selection, real downloads, data compatibility, and cross-platform business parity remain unverified.

## Safety holds

- A prior WSLg run displayed personalized account/download-history content. Its three performance runs are invalidated. Do not use them as a baseline, enable the old sampler/CDP entry points, or infer a product-performance result from them.
- Metadata-only inspection found `cookie.txt`, `member_config.json`, and `download_history.json` names under both backend runtime configuration and an existing ignored build-staging runtime directory. Their contents and sensitivity are unknown and were not opened or hashed. The old recursive staging path could copy this state into a package and could erase existing staging data. **Do not inspect, move, delete, overwrite, rebuild through the affected path, or distribute affected artifacts until an explicitly scoped quarantine procedure is authorized.** Preserve the staging tree and Phase 5 artifacts.
- The source-level QA path guard has not been exercised in packaged Electron under an independently isolated OS boundary. GUI, audio, memory and feature tests that could reach the live WSLg/host profile remain paused.

## Environment and required evidence still missing

- No independently commissioned, disposable Ubuntu 24.04 VM/container with OS-level file/process/network isolation evidence is available. WSLg is not an acceptable substitute for this boundary.
- The WSL native Docker verification previously failed because the native CLI/Unix socket was unavailable. Docker Desktop socket repair was not repeated. Installing WSL Docker Engine requires a normal, user-approved `sudo` operation; no Docker data, global context, or user groups were changed.
- No authorized test-account QR scan has been performed in a commissioned isolated application. Do not provide passwords, cookies, or tokens.
- No clean interactive Windows VM is available. This blocks Windows installation acceptance, but does not by itself block an independently accepted Linux release.
- DEB system install/upgrade/uninstall, clean-container GUI/business regression, standard-FUSE AppImage on an isolated Linux desktop, native Wayland/Niri/PipeWire behavior, genuine account/download parity, full audio regression, and the real eight-hour soak are not passed.

## Safe continuation gate

1. The requested narrow authorization was granted. At the exact-path check, all six files were absent and both named directories were empty, so nothing was moved; do not broaden the search. If one of the six exact paths reappears, re-check metadata and lock state before considering a reversible move.
2. Provide a genuinely disposable Ubuntu 24.04 QA VM/container without host HOME, profile, downloads, D-Bus, Docker socket, or host network mounted; alternatively authorize normal `sudo` installation of the documented independent WSL Docker Engine for container-only tests. A native desktop/VM is still needed for FUSE and desktop integration.
3. Commission Electron/Node/Python persisted paths and OS file, mount, network, IPC, and process boundaries using synthetic markers. Only then resume isolated packaged GUI/audio/performance tests.
4. Run the real account workflows only after isolation is proven and an authorized test account is ready for interactive QR approval.
5. Require every final result and artifact to identify the exact source manifest and tested package SHA-256. Keep performance variance, any untested original feature, or any blocked required check closed at the release gate.

No new application build, installation, GUI launch, performance sample, or user-data migration was run in this checkpoint. Existing production settings, credentials, downloads, and ignored runtime/staging state were not opened or modified.

## Phase 6B checkpoint — 2026-12-05

- The six explicitly authorized paths were checked by exact path only. All six files were **absent**; the two exact `runtime/config` parent directories were empty. No file metadata or exclusive-open test was possible for absent files, and no file was moved. No other runtime paths were inspected. `Get-CimInstance Win32_Process` was denied; `Get-Process` returned no matching Aria/Electron/Python process names, which is not a full OS handle audit.
- Read-only member-name listings of the preserved Phase 5 DEB (10,409 entries) and AppImage (10,414 entries) found zero exact matches for the six names or `runtime/config` paths. Archive contents were not extracted or executed; this is a path-name check, not proof that every embedded file is harmless.
- Runtime inputs passed the existing hash/allowlist validator: 29 inputs (CPython archive + 28 wheels), manifest SHA-256 `e327534826ab6bf81f50f849e555d338a1073b3c1a1aa7f56dcda03ad2ce81bd`.
- The package-input self-test passed, including synthetic sensitive-path rejection. A fresh allowlisted source snapshot was created at `release/phase6/source-snapshot-preflight-20261205-01`; all 273 listed files re-hashed successfully, snapshot manifest SHA-256 `168a7aa48b5acbe0e13e795f87bd6f9f525665b9401d2f9bdeac8213e7b49926`. None of the six named paths appears in that snapshot. This is a build-input snapshot, not a built package.
- The WSL Ubuntu distribution was started for archive metadata inspection. A pinned Node `24.11.1` Linux archive passed its official SHA-256 check in a temporary directory; the Linux synthetic package-input suite then passed **4/4**, including the symlink escape case, and the temporary toolchain was removed. No persistent Linux Node install was made. The WSL Docker Engine/socket remains unavailable; no sudo installation was performed. No Linux app build, app launch, GUI, performance or business-flow test was run. The old WSLg GUI sampler remains disabled.
