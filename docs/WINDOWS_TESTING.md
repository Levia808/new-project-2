# Windows 原生桌面验收

在具备交互桌面与音频设备的干净 Windows 11 x64 VM/测试机拍摄空白快照。准备实际候选安装包，从独立清单读取 SHA-256，不得沿用开发 profile 或历史安装目录。用管理员授权的干净 VM 执行 `tests/packaging/windows-install-smoke.ps1 -Installer <完整路径> -Sha256 <哈希> -DisposableWindowsVm`。脚本检查哈希、记录签名状态、实际静默安装到带空格的独立目录并等待主窗口；它不会自动卸载或把其它用例判为通过。脚本 PowerShell 语法检查 PASS，部署未执行。

同一个哈希还需验证交互式安装及快捷方式、含中文路径、真实音频输出和异常中断、Player 页面及窗口缩放、媒体按键、托盘、设备热插拔、休眠/恢复、子进程树、升级和卸载/保留用户资料。基准使用整棵进程树 Private Working Set，包含 Chromium 与 Python，记录冷启动五次及窗口交互标记。Windows 10 按最终运行时的支持范围单独执行。完成后恢复 VM 快照，不在开发机清理真实用户资料。本轮没有可用的干净交互式 VM、未部署安装包。

## Phase 4 本机执行状态（2026-12-05）

Windows x64 NSIS 已生成。对 `release/windows/Aria-0.4.10-windows-x64-setup.exe` 校验 SHA-256、提取 payload 和运行内置 Python 后端均通过；安装器未执行。本机已有 Aria 工作实例且禁用 Windows Sandbox/Hyper-V，须在干净 Windows 11 VM 运行项目目录下的 `scripts/test-release.ps1 -Mode windows -Artifact <实际 EXE> -Sha256 <release/checksums/SHA256SUMS.txt 中的摘要> -DisposableWindowsVm`。EXE 未签名，仅受控测试。

## Phase 5 测试对象

选择 `release/phase5/windows/Aria-0.4.10-windows-x64-setup.exe` 与 `release/phase5/checksums/SHA256SUMS.txt`；不要使用上一阶段同名的 `release/windows/` EXE 代替。Phase 5 新包仍为 `NotSigned`，Windows 桌面安装 **BLOCKED**，未执行安装器。不要在已有播放器及固定服务端口仍活跃的宿主机强行安装。只有可交互且可丢弃的 Windows VM 才运行 `test-release.ps1 -Mode windows -Artifact <Phase 5 EXE 完整路径> -Sha256 <Phase 5 哈希> -DisposableWindowsVm`。
