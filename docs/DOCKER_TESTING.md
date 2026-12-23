# Docker 安装测试 · 开发检查点

测试镜像独立于构建镜像，基于 Ubuntu 24.04。仅绑定候选产物目录（只读），先按调用方提供的 SHA-256 校验，然后真实部署包；App 以非 root 启动。不会下载账号数据，不挂载工作树或 node_modules。默认容器断网、无 privileged 或禁用沙箱参数。

在项目目录设置 `ARIA_ARTIFACT_DIR`（候选目录）、`ARIA_ARTIFACT`（包名）、`ARIA_SHA256`（待验包哈希）、`ARIA_FORMAT`（`deb`、`appimage` 或 `appimage-extract`），可选 `ARIA_UBUNTU_IMAGE`（钉住 digest），执行：

```sh
docker compose -f docker/compose.yaml build installed-x11
docker compose -f docker/compose.yaml run --rm installed-x11
```

当前脚本只验 DEB 部署、X11 映射窗口及卸载后入口移除；设置了 PulseAudio 虚拟输出但**没有对播放波形做断言**。`appimage` 模式不模拟 FUSE；缺少设备时不能按标准方式验收，可另跑 `appimage-extract`，结果须分别记录。未实现 Weston/Wayland runner、MPRIS/playerctl 验收、实际音频、资源采样及长时间压力回归。由 VM 或原生 GNOME、KDE 和 Niri 补测桌面能力。Compose 配置解析 PASS；Docker Desktop Linux 管道不可用，镜像、安装、运行均 BLOCKED。

## Phase 4 本机执行状态（2026-12-05）

Docker Desktop 后端在两个已证实的 AF_UNIX 端点故障后仍无法启动；没有启动测试容器。先按 [环境记录](ENVIRONMENT_BLOCKERS.md) 恢复，再运行项目目录中的 `scripts/verify-docker.ps1`、`scripts/build-linux.ps1` 和 `scripts/test-release.ps1`。WSL 的独立 Python 验证不能替代 Docker 安装测试。标准 AppImage 与 extract-and-run 必须分别记录。

## Phase 5 后续入口

可直接使用已校验的 WSL 原生构建产物，无需在 Docker 重建。原生 Engine 安装和验证见 [环境阻塞](ENVIRONMENT_BLOCKERS.md)；成功后在 WSL 的 Linux 目录中设定上述 `ARIA_*`，使用 `/usr/bin/docker --host unix:///var/run/docker.sock compose ...`，不要切换 Windows 用户全局 context。若 socket 权限需要 sudo，使用正常授权，并用显式 `sudo --preserve-env=ARIA_ARTIFACT_DIR,ARIA_ARTIFACT,ARIA_SHA256,ARIA_FORMAT /usr/bin/docker --host unix:///var/run/docker.sock compose ...`；Docker 镜像和容器尚未构建、未运行。WSLg 成功或 FUSE 标准启动都不是这里的干净安装验收。
