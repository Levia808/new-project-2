# Phase 4 · 实际构建检查点

**Development Build，仅受控验证。不是 Release Candidate 或 Stable Release。**

- Windows x64 原生构建生成了 `Aria-0.4.10-windows-x64-setup.exe`。首次打包失败（Electron、electron-builder 依赖分类），第二次失败（`--config.directories.output` 覆盖了旧 Vue Electron 插件完整配置，打入源码树并缺少根级 `background.js`）。保留插件配置，改为仅将该次构建产生的精确文件名复制到 artifacts。第三次生产构建、Electron 45.6.1 打包和 NSIS 均完成。原始日志、实际构建身份和源码清单位于 `release/`。
- Windows 和 Linux 的独立 CPython 均使用 3.11.18，固定发布归档和项目要求的 wheels。Windows 对最终 EXE 做 SHA-256 与 7-Zip 只读提取检查；从该包提取出的 Python 启动真实后端，临时回环 `/health` 和 `/` 均 HTTP 200。没有执行安装器。Linux 仅在 WSL Ubuntu 原生 `/tmp` 进行相同的离线 wheels 安装、SSL 导入与回环服务检查；没有生成 Linux 安装包。
- 真实 Electron 13.6.9 开发夹具暴露逐字进度无高亮，修复 Vue DOM 刷新和空节点缓存后，13.6.9 与 45.6.1 对同一夹具通过。验证范围为真实 DOM、Canvas2D、IndexedDB、受控 preload、NowPlaying 经过时间跳转的逐字进度；截图为 Windows **夹具**，不是安装后的页面；无音频设备输出证据。
- Phase 4 Windows 构建通过 16 项目标源码回归。Docker Socket、Windows VM 与主机占用端口见 [环境阻塞](ENVIRONMENT_BLOCKERS.md)。完整 GUI、真实音频、性能、稳定性、迁移、正式授权及许可证交付均未验收。

[构建报告](../release/reports/BUILD_REPORT.md) · [机器可读结果](../release/reports/TEST_RESULTS.json) · [复现命令](BUILD.md) · [发布关卡](RELEASE_CHECKLIST.md)
