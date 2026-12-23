# 安全检查点 · 2026-12-05

Electron 主窗口通过命名的 DesktopBridge 调用预定义 IPC，使用 `contextIsolation: true`、`nodeIntegration: false` 和 `sandbox: true`；渲染器不再直接导入 Electron。IPC 传入主进程时校验所属 WebContents、顶层帧、应用 origin/路径与参数；订阅不向页面传递原始 IPC 事件并可注销。NSIS/Linux 校验和实际沙箱运行仍未验收。Linux 启动移除了 `no-sandbox`、`disable-gpu-sandbox` 和 `in-process-gpu`。桌面设置只同步主进程需要的字段；替代音源调用不再传入 renderer 提供的可执行文件路径，移除了会误导用户的自定义可执行路径控件，未删除已有设置或凭据。停止在该 IPC 路径记录供应商配置、错误正文或媒体元数据。

主页面保留原 HTTP origin 以保留 IndexedDB/localStorage。仅提供指定的 UI 文件和静态资源目录；主页面有 CSP（同源脚本，拒绝 object、frame、非同源表单）；主窗口限制到本地 UI，Last.fm 使用独立沙箱窗口和精确回调，不共享主 Session。命名 IPC 源码策略测试已通过，Electron 45.6.1 真实夹具确认受控 preload、隔离渲染器及无直接 Node 权限；安装后的完整 IPC 和安全边界仍未验收。

**正式发布仍阻断：**

1. Phase 4 已锁定 Electron `45.6.1`，真实夹具和 Windows Development Build 已使用该版本。仍须进行最终 Windows/Linux 已安装运行回归、后续补丁复核、第三方漏洞及签名检查。Electron 13 只用于隔离诊断，不可分发。
2. Phase 5 启用主窗口 `webSecurity: true`，主进程给所属顶层应用页面的同源 `/api`、`/backend` 和 `/player` 请求注入独立随机网关凭据；Node 私有回环端口随机分配，Python 进程按受限路径代理并校验单独的实例凭据。生产模式沿用 UI origin，未绕过 Chromium CORS。WSLg 工件验证了授权服务请求、拒绝未授权请求与错误 Host，以及沙箱渲染器无法直接访问 Node。仍需完整发布级评审：真实登录、旧 Cookie 恢复与日志脱敏、Node 供应商代理参数、端口冲突和跨实例、外部音源/封面 CORS 与下载。CSP 尚未收紧全部 `connect-src`；未宣称覆盖 SSRF 或所有供应商 API 参数。
3. 共享凭据轮换、其余日志脱敏、第三方安全与许可证评估、完整外部服务验收、用户数据迁移与回退仍待完成。未扩展绕过版权、会员限制或访问权限的能力。

官方参考：<https://releases.electronjs.org/schedule>、<https://releases.electronjs.org/release/v45.6.1>、<https://www.electronjs.org/docs/latest/tutorial/security>。
