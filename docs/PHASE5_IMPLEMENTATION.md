# Phase 5 · 已验证检查点

以 [Phase 5 r3 工件、日志和机读结果](../release/phase5/RELEASE_NOTES.md) 为准。当前没有签名、未公开发布。AppImage 进行了标准 FUSE 启动；DEB 只是实际载荷提取运行，Windows 尚未安装。代码、窗口和本地服务安全变化见 [安全报告](../release/phase5/reports/SECURITY_REPORT.md)。

## 复测同一哈希的 WSLg 工件

Ubuntu WSL 里由普通用户执行。脚本校验工件，下载签名 APT 仓库中的用户态库和测试字体，不执行系统安装。需要 WSLg；音频模式需要可创建 `module-null-sink` 的 PulseAudio，会检查不改变默认输出，并记录该独立 monitor 的 S16LE。不会使用宿主真实 Aria 配置，也不会禁用 sandbox。选择新的结果目录以保留先前日志。

```bash
root='/mnt/c/Users/27418/Documents/New project 2'
project="$root/YesPlayMusic-src/YesPlayMusic-master"
release="$root/release/phase5"
dbus-run-session -- env ARIA_AUDIO_FIXTURES="$release/fixtures/audio" \
  bash "$project/tests/packaging/wsl-artifact-smoke.sh" "$release" "$release/logs/retest-local"
```

环境依赖按 [复现构建](BUILD.md) 和 [待操作入口](ENVIRONMENT_BLOCKERS.md) 处理。下一发布关卡：Windows 干净 VM 安装、WSL 原生 Engine 或 Desktop 恢复后 Docker 安装、授权账号、缓存迁移/回退、完整许可证 SBOM、性能和 8 小时。现有安全修改或包内容改变时，双平台快照与工件必须重建并复测。
