# 构建复现 · Phase 5 Development Build

维护主线：`YesPlayMusic-src/YesPlayMusic-master`；仓库根另含 `Netease_url-main`。构建脚本从当前工作树复制只读输入到新目录并记录 Git HEAD、实际 dirty 状态、源码 SHA-256 清单和运行时输入清单；不清理当前工作树。正式发布关卡见 [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)。

## 已验证的 Windows x64 构建

在项目目录使用 Node `24.11.1`。依赖用 `npm ci --legacy-peer-deps --no-audit --no-fund`，Electron 固定 `45.6.1`，只有旧 Webpack 4 编译命令需要 `NODE_OPTIONS=--openssl-legacy-provider`。`prepare-environment.ps1` 默认只读，不会安装软件。正式安装验证使用干净 Windows VM；不要在已有用户配置上验收。

两套输入目录分别装 `python.tar.gz`（顶层 `python/`）、`wheels/` 和 `SHA256SUMS`，每行格式 `<sha256>  <相对文件>`。Astral `20261201` 的 CPython 3.11.18 `install_only` 归档与每个 PyPI 固定版本二进制 wheel 必须按发布方摘要校验。Windows 资产 `cpython-3.11.18+20261201-x86_64-pc-windows-msvc-install_only.tar.gz` 的 SHA-256 为 `d43c7fd5ee3382cc92cdc4f7de18d075f9d8354565a7d47b2ca8d83ae0750e0d`；Linux GNU x86_64 同版本资产的 SHA-256 为 `5d3be3d499b5b68b95f06e310a1d79fddaad5012b0b657f292e649bda355b749`。不能用开发机 `.venv`。本机 Phase 4 输入在 `%TEMP%`，无需再次下载；其他机器要照已审阅的清单重建。清单摘要包括原始编码和换行。

```powershell
# 在 YesPlayMusic-src/YesPlayMusic-master 下运行；构建输出不得已存在。
.\scripts\prepare-environment.ps1 -CheckExecution -CheckNetwork
$env:npm_config_offline = 'false' # 仅用于本机先前默认离线的问题
.\scripts\build-windows.ps1 -OutputDirectory (Join-Path $env:TEMP 'aria-next-win-x64') `
  -ElectronVersion 45.6.1 -PythonVersion 3.11.18 `
  -RuntimeInputs (Join-Path $env:TEMP 'aria-phase4-win-runtime-20261205') `
  -RuntimeManifestSha256 08a03182468d68cf7b75743e31c2165daedf76bbf05e6a0ba7adc05ef0003781
```

不要给旧 Vue Electron 插件传 `--config.directories.output`，它会替换已合并配置并改变 `directories.app` 和资源清单。在一次性源码目录内采用插件默认打包目录，脚本只复制精确命名的安装器。使用 `--publish never`；当前 EXE 未签名，不能当公开发布包。

## Linux amd64：WSL2 原生构建（已实测）

从项目目录执行以下命令。Windows 端从**当前工作树**导出允许清单内的源码（包括有效未提交修改）；WSL 端重新校验清单，随后在原生 ext4 的独立目录安装 Node 依赖、暂存 Linux CPython 和构建。不会从 Windows 复用 `node_modules`、二进制或 `.venv`。WSL 的 `/tmp` 可能随着会话结束消失；脚本已将工件、清单和构建输入记录复制回 Windows 指定的新目录。

```powershell
.\scripts\build-wsl-linux.ps1 -Distribution Ubuntu `
  -OutputDirectory (Join-Path $env:TEMP 'aria-next-wsl-amd64') `
  -RuntimeInputs (Join-Path $env:TEMP 'aria-phase4-linux-runtime-20261205') `
  -RuntimeManifestSha256 e327534826ab6bf81f50f849e555d338a1073b3c1a1aa7f56dcda03ad2ce81bd
```

发布前必须逐字节比较 Windows 与 Linux 的 `SOURCE-SHA256SUMS.txt`，并以测试工件的 SHA-256 对照交付目录。实际同源成果在 [Phase 5 发布记录](../release/phase5/RELEASE_NOTES.md)。

## Linux Docker 备用构建（当前 Engine 不可用）

这条路线不是 Linux 构建的前置条件。Docker Engine 恢复后，从项目目录运行以下命令。该索引已按官方 Registry 响应字节核对 SHA-256，确认含 Linux amd64；本机 WSL 校验了独立 CPython、全部 Linux wheels 和临时回环后端。两者都不是 Docker 打包或 DEB/AppImage 运行证据。构建镜像 apt 依赖尚未固定到快照；不承诺比特可复现。

```powershell
.\scripts\verify-docker.ps1
.\scripts\build-linux.ps1 -OutputDirectory (Join-Path $env:TEMP 'aria-next-linux-amd64') `
  -ElectronVersion 45.6.1 -PythonVersion 3.11.18 `
  -NodeImage 'docker.io/library/node:24.11.1-bookworm@sha256:9a2ed90cd91b1f3412affe080b62e69b057ba8661d9844e143a6bbd76a23260f' `
  -RuntimeInputs (Join-Path $env:TEMP 'aria-phase4-linux-runtime-20261205') `
  -RuntimeManifestSha256 e327534826ab6bf81f50f849e555d338a1073b3c1a1aa7f56dcda03ad2ce81bd
```

预期为 `aria_0.4.10_amd64.deb` 和 `Aria-0.4.10-linux-x86_64.AppImage`，随后按 [DOCKER_TESTING.md](DOCKER_TESTING.md) 将实际产物的 SHA-256 传给 `test-release.ps1`。用原生 WSL Engine 时，在 WSL 的 ext4 独立目录复制并核对同一源码快照、运行时输入，以 `/usr/bin/docker --host unix:///var/run/docker.sock buildx build` 调用 `docker/build/linux.Dockerfile`，传 `ARIA_NODE_IMAGE`、`ARIA_APPROVED_ELECTRON`、`ARIA_PYTHON_VERSION`、`--build-context runtime=<目录>` 和 `--target artifacts --output type=local,dest=<新目录>`；不要复用 Windows `node_modules`。详见 [环境记录](ENVIRONMENT_BLOCKERS.md)。

源码诊断可在一次性 checkout 中用 `node --test --test-isolation=none tests/v90_20261205_phase2_behavior_check.js tests/desktop-ipc.test.js tests/packaged-backend.test.js tests/local-api-trust.test.js`；这些测试及 `.github/workflows/aria-ci.yml` 的源码检查不替代安装验收。FFmpeg、完整 SBOM/许可证及签名仍未验收。
