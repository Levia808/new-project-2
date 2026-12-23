# Security Incident Record — Phase 6A

日期：2026-12-05。关联原始脱敏记录：`release/phase6/reports/TEST_ISOLATION_INCIDENT.md`。不重新打开已删除的个性化截图；不访问真实用户 Cookie、Token、数据库、下载历史、配置或账户资料。

## 已确认

- 一次 WSLg 自动化画面曾显示个性化账户/下载历史内容；因此该轮及另外两轮性能结果全部作废，不用于分析或对照。
- 后续两次短启动无法建立主进程 Inspector；记录的 profile 隔离标志为 false，进程以 SIGKILL 结束。这些是 BLOCKED，不是隔离、功能或性能证据。
- 自动化曾尝试通过 `ariaDesktop.saveDesktopSettings({ closeAppOption: 'exit' })` 写入关闭选项。源码链路可将设置 IPC 经 `desktopSettings` 校验后持久化到 Electron Store。**实际历史目标目录、写入是否成功及原设置值均未独立确认**；不推测、不恢复、不检查生产配置。
- 已删除当时三份性能输出目录；不得恢复/引用其数据。保留的 Phase 5 报告和包没有在本次调查中打开或修改。

## 源码确认（不等于历史根因）

- `src/background.js` 在 `Background` 构造时创建 `electron-store`，随后才调用 `app.requestSingleInstanceLock()`；构造 Store 前未发现现有 `app.setPath('userData'/'sessionData')`。
- `electron-store` 通过 `app.getPath('userData')` 得到默认目录；Electron Chromium Session 的存储还受 `sessionData` 影响。历史实际路径没有 OS 文件访问证据。
- 内存采样器设置临时 HOME/XDG 并传入 Chromium `--user-data-dir`，但这些动作本身不证明 Electron Store/Session、Python、Node、IPC 或宿主挂载已隔离。
- `src/electron/services.js` 用 `NETEASE_URL_RUNTIME_DIR`，否则写入 Electron `userData/netease-url`；Python 子进程继承应用环境，以 backend 目录为 cwd，并将下载/日志/Cookie 指向 runtime 子目录。
- 源码中 Renderer Gateway 使用 `127.0.0.1:27232`、Python API 默认 `127.0.0.1:51230`，Node API 绑定本地系统端口；单实例锁在 Store 创建后申请。存在需要命名空间隔离的跨实例风险，但没有证据证明事件中实际连接、复用或控制了哪个生产服务。

## 尚未证实的假设

不能排除，也不能确认：Electron 的实际 userData/sessionData 落到宿主配置；测试连接已运行的生产 API/进程；固定端口竞态；复用了 Python 服务；继承外部环境；错误 Session/Profile；或单实例机制将启动路由到已有实例。不得为验证这些假设探测生产端口/文件或启动生产应用。

## 影响与处置

- 测试退出脚本尝试把 `closeAppOption` 设为 `exit`，原值未知，历史写入路径未知。不要自动恢复未知值；如用户希望确认，请在其自行选择的目标 Aria 配置中检查关闭行为并手动恢复偏好。本次未触碰生产配置。
- 目前没有记录显示真实凭据被读取、打印或外泄；但历史 profile 路径未验证，不能把“未发现”解释为已证明没有访问。
- 已停用旧 WSLg GUI/性能/CDP 入口，并移除测试退出时写入关闭设置的代码；新增 Electron userData/sessionData 路径守卫、Python 下载路径 QA confinement 与 Python 子进程环境 allowlist。源代码和单元级整改不等于隔离验收。

## 复测门槛

只在独立 Docker/可丢弃 VM 上，以合成标记和外部 OS 证据通过 `TEST_ISOLATION_REPORT.md` 后，才恢复 GUI、业务和性能测试。既有截图不得恢复；不使用生产账户数据证明隔离。

## 2026-12-05 follow-up: build-staging state risk

Without opening file contents, metadata inspection found the filenames `cookie.txt`, `member_config.json`, and `download_history.json` under both `Netease_url-main/runtime/config/` and `YesPlayMusic-src/YesPlayMusic-master/build/netease-url-backend/Netease_url-main/runtime/config/`. Whether these files contain valid credentials or personal data is unknown. No hashes were computed.

Static source review found that the backend preparation script recursively copies `runtime/config` into staging, recursively removes the pre-existing staging backend first, and the Electron Builder configuration packages the entire staging directory as an extra resource. The ignored `runtime/` tree is not protected from this path. The script was not run because doing so could overwrite/delete existing modified and ignored staging data. No post-finding package build or distribution occurred. This is a potential inclusion risk; inclusion in an existing artifact has not been verified.

No production settings or historical runtime files were opened. Do not inspect or restore the unknown `closeAppOption` value. Keep GUI acceptance paused; request explicit user authorization before any inventory/quarantine operation on the listed state files.
