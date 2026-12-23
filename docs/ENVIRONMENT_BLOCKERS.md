# Phase 4 · 环境阻塞与恢复记录

2026-12-05（本机日志为 UTC+08:00）。Docker Desktop `4.85.0.235549`，Windows 11 25H2 `26200`；CLI `29.6.2`、Compose `5.3.1`，context `desktop-linux`。本轮没有重置 Docker、删除数据、关闭 WSL 全局实例、修改安全设置、重启系统或上传诊断。

| 阻塞项 | 失败命令或验证 | 实际错误及诊断 | 用户所需的最小操作 | 恢复后的验证 |
|---|---|---|---|---|
| Docker Desktop Linux Engine | `docker --context desktop-linux info --format '{{.OSType}}'`；`docker --context desktop-linux version` | 初始 Linux named pipe 不存在；两处 socket 隔离后再次启动，后端仍不能处理新建的 `dockerInference`；最后一次 CLI 复查 15 秒未返回。Windows `fsutil reparsepoint query` 对原 `dockerInference` 返回 1920。确认的是 Windows 主机服务启动错误，底层原因未定，不归因于 WSL2。 | 先完整退出 Docker，按 Docker 官方说明备份持久数据，再管理员原地升级支持该修复的官方稳定版；不卸载，不恢复出厂。如仍失败，改走下述 WSL2 路线。 | 执行 `scripts/verify-docker.ps1`：版本、Linux Engine、`hello-world`、Ubuntu、Compose、挂载读写和依赖源 HTTPS 全部成功才算 PASS。 |
| WSL2 备用 Engine | `wsl -d Ubuntu -- sh -lc …` | WSL2 Ubuntu 24.04.3 x86_64/systemd 可用；缺少原生 `dockerd` 和 `/var/run/docker.sock`，`sudo -n -l` 不可用。用户 Ubuntu 未做系统改动。 | 在 Ubuntu 终端按官方签名 APT 源步骤自行完成 `sudo` 安装。不要卸载 Desktop 或移除已有 Docker 数据；不额外改组。 | 在 Ubuntu 内明确使用 `/usr/bin/docker --host unix:///var/run/docker.sock` 验证版本、Compose、实际容器；不要让 Desktop CLI 指向备用 Engine。 |
| Windows 已安装 GUI | 旧 Aria 正占用 `10754`、`27232`，旧 Python 占用 `51230`；查询 `Win32_OptionalFeature` | 本机 Windows Sandbox、Hyper-V 功能状态均为 2（禁用），未确认可用的干净 VM；未覆盖当前 Aria、未停止现有播放或服务。 | 提供交互式 Windows 11 VM 来验收已生成的 EXE；如仅需本机源码补测，先手动退出旧 Aria 和它的 Python 服务并确认端口空闲。本机补测不代替 VM 安装。 | 运行 `scripts/test-release.ps1 -Mode windows -Artifact <exe> -Sha256 <实际哈希> -DisposableWindowsVm`。 |
| `spawn EPERM`、npm 离线、审批 502 | 初始沙箱内 Node 子进程与 npm 探针 | 后续通过授权的执行环境，npm Registry、Electron 发布下载、子进程创建、真实 Electron 夹具和 NSIS 打包均可用；不是当前全局阻塞。 | 无需更改系统安全或 TLS；网络安装用仓库锁文件与允许的正式执行环境。 | `scripts/prepare-environment.ps1 -CheckExecution -CheckNetwork`。 |
| Linux 打包及干净安装 | 依赖可验证，无可用 Docker Engine | 本机 WSL 独立 CPython + wheels 已实测，尚未执行 Docker build 或安装；ffmpeg/元数据功能也未在最终包验收。 | 先恢复 Docker 或提供一个可用的 Linux Engine。 | `scripts/build-linux.ps1` 构建，再对准确哈希的包运行 `scripts/test-release.ps1`。 |

## 已执行的 Docker 恢复

1. 读取 Desktop 版本、进程、服务、context、named pipe、后端日志、运行目录元数据及 ACL；通过 `wsl --list --verbose` 和 Ubuntu 启动验证两套环境。原 `Docker\run` 只有三项零字节 reparse point。初始后台服务已停止。
2. `recover-docker.ps1 -WhatIf` 后，同卷原地重命名运行目录为 `%LOCALAPPDATA%\Docker\run.backup-20261204-180702-109Z`。Desktop 自行重建 `run`，第一次重启越过 Inference manager 后，日志明确报 `%LOCALAPPDATA%\docker-secrets-engine\engine.sock` 同类错误。
3. `docker desktop stop --timeout 20` 报无法停止。在确认 `docker-desktop` WSL 发行版未运行后，仅停止该次失败启动的 Desktop/后端进程。Secrets Engine 目录经检查仅有零字节 `engine.sock`，无其他文件；`-Endpoint Secrets -WhatIf` 后备份为 `%LOCALAPPDATA%\docker-secrets-engine.backup-20261204-180907-911Z`。两个备份都保留，未读取凭据。
4. 第二次重启在新创建的 `Docker\run\dockerInference` 再次失败。Docker Client/Server 复查未通过，`hello-world`、Ubuntu 容器、Compose 容器、挂载和容器网络 **BLOCKED**。停止重复改名/重启；不把旧 socket 移回活跃路径，也不尝试删除备份。

[本机日志节选](../release/logs/docker-recovery.log)。上游 [#460](https://github.com/docker/desktop-feedback/issues/460) 和 [#554](https://github.com/docker/desktop-feedback/issues/554) 有对应的两类端点；[#531](https://github.com/docker/desktop-feedback/issues/531) 还记录了新建 socket 立即失败，与本机最后一次观察一致，但未验证其设置绕行。上游 #554 的评论称预计在 4.92 修复，也有用户报告 4.95 不再复现；4.92 官方发布说明未明确列出这一端点错误，不能据此认定本机可恢复。

- **首选**：[Docker 官方备份说明](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/)及[发行说明](https://docs.docker.com/desktop/release-notes/)。保留原安装方式和存储位置，使用官方签名包，更新后从项目目录运行 `./scripts/verify-docker.ps1`；升级未在本轮执行。
- **备用**：给目前的 WSL Ubuntu 配置 [Docker 官方 Ubuntu APT 仓库](https://docs.docker.com/engine/install/ubuntu/#install-using-the-apt-repository) 后，用户在该终端执行 `sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin`，必要时 `sudo systemctl start docker`。不要求把 daemon 绑定 TCP。使用 WSL 原生文件系统中的独立源码快照，核对源码清单；用原生 `/usr/bin/docker` 构建及测试，与 Desktop context 保持隔离。两个方案任选一个，不应为了继续打包重复尝试已证实无效的目录修复。

## Phase 5 复查（2026-12-05）

- **Linux 构建 PASS**：不依赖 Docker。由 Ubuntu 24.04.3 WSL2 原生文件系统完成 x64 DEB 和 AppImage，使用签名 APT 源下载缺失用户态库只供隔离测试，未向 Ubuntu 系统安装依赖。WSLg 的 DEB 解包运行与 AppImage 标准启动均有独立证据；无 sudo 未运行 `dpkg -i`，未做 Windows 主机并行覆盖安装。
- **Docker BLOCKED**：保留原运行目录备份；没有重复改名或重启。Docker 官方发行说明列出的最新稳定版本为 **4.101.0（2026-11-30）**，未在本机升级。若选择 Desktop 路线，请先按官方流程安全备份，再用官方签名安装器原地更新，执行 `verify-docker.ps1`。不重置、不卸载、不迁移既有数据。
- **独立 WSL Engine**：`scripts/prepare-wsl-docker.sh` 在现有 Ubuntu 中的语法检查和默认无修改入口 PASS；`--verify` 实际退出 1（`Native CLI or Unix socket unavailable.`）。选择该路线时在 Ubuntu 终端执行下列命令，正常接受 sudo 提示；默认不会改用户组、全局 context 或开放 TCP。Docker 的干净安装关卡随后才能执行。

```bash
cd '/mnt/c/Users/27418/Documents/New project 2/YesPlayMusic-src/YesPlayMusic-master'
bash scripts/prepare-wsl-docker.sh --install
bash scripts/prepare-wsl-docker.sh --verify
```

- **Windows 干净安装 BLOCKED**：旧实例和固定端口仍在使用，不替换或停进程。Windows Sandbox/Hyper-V 未启用；提供交互式 Windows 11 干净 VM 后，根据 [Windows 验收](WINDOWS_TESTING.md) 运行哈希门禁脚本。

## Phase 6A 隔离整改状态（2026-12-05）

- **WSLg GUI/性能测试：暂停**。个性化账户/下载历史曾显示，历史三轮性能样本无效；不得复用。旧 GUI/CDP 入口已 fail-closed，不能作为验收入口。
- **独立 Docker Engine：BLOCKED（沿用 2026-12-05 已记录的 --verify 失败，本轮未重复修复 Docker Desktop；本轮也未安装 Engine）**。系统级安装请求未获执行授权，需用户在 Ubuntu 终端自行确认 sudo；源码侧 `src/electron/qaIsolation.cjs` 与隔离文档已新增，但未在 Electron/Linux 上运行，不能据此放行 GUI 测试。
- **一次性最小环境操作**：若同意在现有 Ubuntu 24.04 WSL 中安装独立 Engine，请在 Ubuntu 终端、以普通用户执行下列两条命令并接受标准 sudo 提示。脚本将校验 Ubuntu 24.04/amd64/systemd、Docker 官方 APT 签名密钥；安装 Docker Engine/CLI/containerd/Buildx/Compose；不加用户组、不开放 TCP、不改 Docker Desktop、不停现有 Aria。`--verify` 会启动临时容器并进行仓库 HTTPS 连通验证，不会启动 Aria，也不挂载用户 HOME。若不希望对现有 WSL 安装系统包，请提供一次性 Ubuntu 24.04 VM/可丢弃 Linux 环境，后续同样执行受控验证。

```bash
cd '/mnt/c/Users/27418/Documents/New project 2/YesPlayMusic-src/YesPlayMusic-master'
bash scripts/prepare-wsl-docker.sh --install
bash scripts/prepare-wsl-docker.sh --verify
```

- **独立 GUI/真实桌面环境：尚未提供**。Docker Engine 只能作为容器干净安装与合成数据测试的一部分；AppImage 标准 FUSE、Wayland/Niri、真实桌面音频与用户授权扫码须在无宿主数据挂载的独立 Linux VM/桌面另行验收。
- 隔离通过前不运行 `wsl-artifact-smoke.sh`、`phase6-wsl-memory-benchmark.sh`、旧 CDP/Inspector 探针或打包 GUI 测试。

- **Phase 6A build-input quarantine blocker (2026-12-05)**: A metadata-only listing found runtime-state filenames (`cookie.txt`, `member_config.json`, `download_history.json`) in both the backend source and existing ignored build-staging `runtime/config` directories. Contents and sensitivity are unknown and were not read. Static source review shows the staging preparation script copies `runtime/config`, recursively removes the existing staging backend first, and Electron Builder packages that staging tree wholesale. The script/build was not run after the finding; existing modified and ignored staging data must be preserved. Do not inventory content, move, delete, rebuild, or distribute until the user explicitly authorizes a scoped quarantine procedure. The Phase 6 Docker build’s explicit-file copy list appears not to include runtime config, but remains unexecuted. Isolation and package safety remain BLOCKED.
