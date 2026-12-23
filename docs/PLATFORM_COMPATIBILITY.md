# 平台兼容性 · 2026-12-05

| 项目 | Windows x64 | Ubuntu 24.04 x64 / 兼容发行版 |
|---|---|---|
| 生产源码编译 | PASS（非安装包、部分旧依赖为可选警告） | NOT RUN |
| 安装工件 | EXE 未生成 | DEB 与 AppImage 未生成 |
| 安装后窗口、播放、资源占用 | BLOCKED：缺少干净交互式 VM 与候选包 | BLOCKED：Docker Linux engine 不可用且无候选包 |
| 系统媒体、托盘、设备切换、休眠 | NOT RUN | NOT RUN（MPRIS 仅源码级逻辑审查） |
| DPI 与分数缩放 | NOT RUN | NOT RUN（X11、GNOME/KDE/Niri Wayland 均未验收） |

现有 Electron + Howler 播放在 renderer 内；隐藏窗口仍须保留该进程，没有 60 MB 独立播放模式。容器的 X11 窗口测试不是桌面可用性或 GPU 功耗依据。Wayland 的托盘、窗口定位、快捷键和浮层不假设为通用能力。
