# 发布清单 · Phase 5 r3（2026-12-05）

**状态：Development Build，不是发行候选或稳定版。** 当前三工件同源码且哈希一致；Windows 未签名，旧用户安装、资料和历史工件未覆盖。

| 关卡 | 状态 |
|---|---|
| Windows NSIS、WSL 原生 DEB/标准 AppImage 构建 | PASS |
| 双平台业务源码清单、267 个源码文件、三个工件哈希 | PASS |
| Windows EXE 提取和包内 CPython 实例鉴权 | PASS（未执行安装器） |
| AppImage 标准 FUSE、DEB 载荷解包的 WSLg GUI、后台服务与退出 | PASS（DEB 未安装，非 Docker 或原生桌面） |
| WSLg AppleNowPlaying、合成歌词及 Canvas、专用 PulseAudio MP3/FLAC/AAC 回录 | PASS（不代表原生设备或上游视觉完整移植） |
| `webSecurity: true` / 回环实例鉴权 | PASS（定向验证；完整 SSRF/代理、凭据和多实例回归仍缺） |
| Windows 干净 VM、DEB 系统安装、Docker 和原生桌面 | BLOCKED |
| 真实账号、物理音频设备 | BLOCKED |
| WSLg 前台 PSS 样本 ≤200 MB | FAIL（非正式平台基准，但实际样本超过预算） |
| 历史缓存迁移与回退、完整功能、安全、后台性能和 8 小时稳定性 | NOT RUN |
| 分发许可证、完整对应源码、SBOM 及签名 | NOT RUN（实际签名 `NotSigned`，仅收集部分许可证） |

[本轮记录和工件](../release/phase5/RELEASE_NOTES.md) · [TEST_RESULTS.json](../release/phase5/reports/TEST_RESULTS.json) · [环境阻塞](ENVIRONMENT_BLOCKERS.md)。所有正式关卡须对应最终交付哈希。

## Phase 6A 放行补充（2026-12-05）

**当前状态：BLOCKED。** 旧 WSLg 测试显示个性化数据；三轮性能数据作废；不允许据此修正产品或计算性能收益。

| 追加关卡 | 状态 | 放行条件 |
|---|---|---|
| 测试隔离 commissioning | BLOCKED | 独立 VM/容器边界、合成标记、Electron/Node/Python 文件访问证据、mount/network/IPC/进程证明均通过。 |
| 应用 userData/sessionData QA 守卫 | SOURCE-ONLY | 在实际 Electron 45.6.1/Linux 包中验证全部持久化路径、symlink/权限/缺失环境 fail closed。 |
| WSLg 旧采样器与 CDP/Inspector | DISABLED | 仅可由新的独立 QA runner 替代，不得直接恢复旧入口。 |
| 自动化退出偏好写入 | REMOVED | 清理过程不得修改 `closeAppOption` 或其他用户设置。 |
| Release Gate 执行证据链 | IN PROGRESS | 每项 PASS 必须带精确命令、runner/source 哈希、隔离环境身份、时间、退出码和原始日志哈希；本地 JSON/SHA 不是防篡改证明。 |

隔离门禁、真实业务登录/下载、完整音频、安全、缓存迁移、最终包及 8 小时测试未实际通过前，不得生成或标记正式 Linux 交付。
