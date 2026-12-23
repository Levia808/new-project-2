# Phase 6A 测试隔离架构

更新日期：2026-12-05。此文档记录整改边界，不代表隔离验收已通过。

## 环境边界

- **Production**：用户现有 Aria、账户、配置、浏览器存储、下载目录和桌面服务。不得挂载、探测、复制、读写或终止。
- **Development**：源码和依赖；只做静态检查、构建准备及合成夹具。不得将源码树里的运行时目录当作用户数据夹具。
- **QA**：每次运行一个新的唯一 `aria-qa/<run-id>` 根；使用实际构建包、人工生成数据和非 root 用户。根目录不可与 production/development 数据目录共享。

当前合格 QA 首选是独立、可丢弃的 Ubuntu 24.04 VM；DEB 干净安装可由无宿主挂载、无 host network 的 Docker Engine 容器补充。容器中的 AppImage 标准 FUSE 运行不能由解包运行替代，必须在独立 Linux VM/桌面验证。WSLg 与当前 Windows 用户会话不是隔离验收边界。

## 每次 QA 根目录契约

外部隔离启动器先创建根及 `.aria-qa-run` 标记，再启动应用。应用在 Electron `ready`、构造 Electron Store、获取单实例锁、创建窗口、启动 Node/Python 服务前验证并设置：

```text
<root>/<run-id>/
  home config data cache state runtime temp
  electron-user-data electron-session-data logs provider-runtime-data
```

`HOME`、`XDG_CONFIG_HOME`、`XDG_DATA_HOME`、`XDG_CACHE_HOME`、`XDG_STATE_HOME`、`XDG_RUNTIME_DIR`、`TMPDIR` 必须逐项映射到该 run 的固定子目录。应用通过 `app.setPath('userData')` 与 `app.setPath('sessionData')` 将 Electron Store、Chromium Session、Cookie、IndexedDB、localStorage 与 HTTP Cache 导入该根；Python Runtime、Cookie 文件、下载目录及日志统一从 `provider-runtime-data` 分支派生；QA 子进程只继承显式 GUI/XDG/locale/runtime allowlist，不继承宿主代理、Cookie 路径、用户目录或任意环境变量；Python QA 下载目录拒绝越界与符号链接。目录须规范化、`realpath` 一致、无符号链接、属于当前非 root 用户且权限为私有。缺失/歧义即拒绝启动。

应用内部守卫只验证和配置**持久化路径**，不声称它可以证明进程、网络命名空间、挂载、D-Bus 或宿主目录隔离。必须由外部 Docker/VM 启动器及 OS 级文件/进程/网络证据证明这些边界。手工设置环境变量或传 `--user-data-dir` 不构成隔离证明。

## 网络与实例

- QA GUI、Node API、Python API 仅在当前 VM/容器的独立网络/IPC 命名空间内运行；不使用 host network，不挂载宿主 D-Bus 或 Docker Socket。
- 现代码 Node 音乐 API 绑定 `127.0.0.1` 的系统分配端口；本地 Renderer Gateway 使用 `127.0.0.1:27232`；Python API 默认 `127.0.0.1:51230`。旧环境传入的端口变量在 QA 启动时验证/重设。端口隔离依赖 OS 命名空间，不依赖“先探测空闲、稍后绑定”的竞态检查。
- 每次容器/VM 独立运行一个 Aria 实例，使用随机本地鉴权凭据。应用启动握手、PID/命名空间、Docker inspect 或 VM 证据须共同证明服务属于该 run；不能仅以 `/health` 响应或 UI 显示判断。
- 真实账号联网回归与离线隔离自检/性能采样分开运行。在线测试不得继承宿主代理、浏览器 Profile、Cookie、Token 或本地 API 地址；测试账户登录由用户在隔离环境内正常扫码完成。

## 调试与退出

正式包不启用 Remote Debugging 或 Node Inspector。当前依赖 WSLg 的旧 CDP/Inspector 入口已 fail-closed 停用。后续 GUI 驱动优先使用隔离 VM 内的桌面自动化；若必须使用 CDP，只能在独立 QA 命名空间内按独立审批设计，且不得连宿主生产会话。

自动化退出不得调用 `saveDesktopSettings({closeAppOption:'exit'})` 或其他写配置方式来让测试退出。监督器只能向自己创建的 QA 进程组发送终止信号；结束后验证该组已退出，不接触宿主/生产进程。应用设置值不作为清理手段。

## 放行证据

首次 GUI 测试前，独立报告必须包括：合成 production/QA 标记的前后哈希、实际文件访问跟踪、Docker inspect 或 VM 身份、Mount/Network/IPC 边界、进程树、路径 `realpath`/权限结果、Node/Python/Electron Storage 路径、退出与崩溃隔离结果，以及多 run 不共享写目录的结果。应用自报字段、单独的命令行参数或普通 SHA-256 文件清单均不足以单独证明隔离或防篡改。

Phase 6 发布门禁新增 `test-isolation` 必要项和执行元数据检查。普通本地执行记录与哈希只提供可复核的一致性，不是防篡改证明；正式发布还需独立受控 CI/VM 原始日志归档或其他独立执行来源。
