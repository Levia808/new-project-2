# Aria Phase 3 · 交付检查点 · 2026-12-05

**发布状态：Source Checkpoint。没有生成、安装或验收本阶段的 EXE、DEB、AppImage。** 生产源码构建不等于安装包构建；本检查点没有安装包哈希。未修改 Electron 依赖及锁文件，未发布，未修改用户资料。保留开发主线的未提交改动。

| 关卡 | 状态 | 本轮实证 / 下一条件 |
|---|---|---|
| Windows 生产源码（renderer / main / preload） | PASS | Node 24.11.1；Webpack 4 构建用 `NODE_OPTIONS=--openssl-legacy-provider`，`electron:build --skipElectronBuild`。检查 `index.html`、`background.js`、`preload.js` 均存在。仍有资源体积和可选依赖警告。 |
| Phase 2 源码回归、Preload/IPC 源码验收 | PASS | 既有 10 项和新增 4 项，含窗体及帧校验、受限参数、监听注销、隐藏底层 IPC。使用 Node 测试夹具，不是 Chromium 主窗口实测。 |
| v8 音乐库契约 | PASS | 使用实际 Vue 视图方法测试：先恢复有效账号，再获取歌单及歌曲资料；仅有解析/下载权限时不读取用户音乐库；失败后可再试。保留歌单写入的账号权限。v7/v17/v85 静态检查 PASS。 |
| Electron 安全升级 | BLOCKED | 已查官方发布页：`45.6.1` 是 2026-12-03 发布的稳定补丁，v45 计划支持到 2027-04-27（暂定）。本机实际是 `13.6.9`，builder `23.6.0`。npm 默认为 offline；对官方 registry 的限时读取得到 `ECONNREFUSED`，原命令申请升权时审批服务返回 502，未执行升权。缓存未发现候选的 npm tarball 或 Windows zip。 |
| 主窗口隔离和完整 Web 安全 | BLOCKED | 源码使用专用 preload、隔离上下文、沙箱配置和权限规则，移除了 Linux sandbox 绕过。尚未验证实际桌面；遗留跨源请求仍保留 `webSecurity: false`，本地服务无完整鉴权、CSP 未限制所有连接目的地。详见安全说明。 |
| 真实 Electron 隔离夹具 | BLOCKED | `node tests/v91_20261205_renderer_fixture_check.js` 在 `esbuild` 启动时报 `spawn EPERM`；隔离临时资料的 GUI 测试升权请求未执行，审批服务返回 502。没有取得 IndexedDB、沙箱、Canvas 或逐字动画的实时结果。 |
| 安装包构建、命名和哈希 | BLOCKED | 验证 NSIS/AppImage x64 文件名配置和 DEB 的 `amd64` 映射，非真实包。Windows Python 3.13.5 未装 PyInstaller，旧开发 `.venv` 不可重定位；Windows 和 Linux 仍需受支持 Electron 及经校验的独立运行时输入。未尝试把历史包作为新产物。 |
| Linux Docker / Windows 安装冒烟脚本准备 | PASS | `docker compose -f docker/compose.yaml config --quiet` 解析通过，Windows 安装测试脚本 PowerShell 语法解析通过。未执行安装测试。 |
| Linux 干净安装、标准 AppImage、Wayland | BLOCKED | `desktop-linux` 引擎管道不存在，`com.docker.service` 停止，当前 WSL 枚举返回 `E_ACCESSDENIED`。没有用解包运行替代 FUSE 或用 Xvfb 替代原生 Wayland 验收。 |
| Windows 原生干净安装、升级及卸载 | BLOCKED | 未生成 EXE、未获得可用干净 Windows x64 会话。未对本机用户现有配置安装。 |
| MP3、FLAC、AAC 原创夹具解码 | PASS | FFmpeg/FFprobe 8.1 实际产出及重解码；44100/48000/32000 Hz 采样，时长 3.000/4.000/5.024 秒，检出 440/554/658 Hz 的非静音信号（AAC 目标 659 Hz，允许 ±2 Hz）。附 LRC/YRC；不代表系统音频输出。 |
| 安装后音频、真实账号、系统集成、视觉验收 | NOT RUN | 没有安装产物、系统回录或授权真实账号结果。 |
| 历史缓存迁移及旧版回退 | NOT RUN | 本轮未改变历史数据库；旧缓存仍可读，但未纳入合并上限。不能以迁移名义扫描真实用户数据或先删源数据。 |
| 性能、100 次切歌和页面循环、8 小时稳定性 | NOT RUN | 没有同设备进程树、实际音频、启动或纯后台测量。 |
| 完整许可、SBOM、签名和分发 | NOT RUN | 保留 AppleNowPlaying 原署名和许可证；安装包对应源码及 Python/媒体工具/依赖的分发材料尚未验收。 |

## 恢复构建所需操作

1. 修复审批服务可用性，或在获准联网的构建机执行 `npm view electron@45.6.1 version dist.integrity engines --offline=false --fetch-retries=0 --fetch-timeout=15000`，同时验证 Electron 官方二进制和校验文件。若间隔较久，先复核受支持的稳定补丁。锁定实际下载验证的版本并测试依赖 ABI，不用旧缓存替代。
2. 由操作者恢复 Docker Desktop 的 Linux Containers，引擎正常后 `docker --context desktop-linux version` 必须同时显示 Client 和 Server；缺此条件使用独立 Ubuntu x64 构建机并保留真实环境标识。按构建说明提供已验哈希的 Linux 可重定位 CPython / wheelhouse 和 Windows 可重定位 runtime，不复制用户开发 `venv`。
3. 在干净流程执行打包，保存源码快照/差异哈希；使用有交互桌面的空白 Windows x64 VM 和独立 Ubuntu 24.04 测试环境，安装实际产物并记录同一 SHA-256。分开记录虚拟回录、实体设备、FUSE、原生 Wayland 和 8 小时稳定性。

夹具复现命令（从 Aria 目录、使用新临时目录）：`python tests/fixtures/generate-audio.py <new-fixture-directory>`。脚本不下载音频，不读取用户资料，不测试 Aria 或系统音频设备。
