# Aria 架构审计 · Phase 1

日期：2026-12-05。范围：源码审计、非破坏性检查和方案；未改业务代码、设置或登录数据。整机性能基线尚未建立，[测量记录与补测方法](PERFORMANCE.md)区分了实测、源码证据和假设。

## 1. 审计对象与架构

工作树来自 `codex/directory-cleanup`，HEAD `f45d02a`，开始时已有已跟踪修改及未跟踪文件。主审计对象是 `YesPlayMusic-src/YesPlayMusic-master` 的**当前工作树**，不是 HEAD 的干净快照，也不是现成的 `dist_electron`。`YesPlayMusic-rust-v1_20260830` 是另一个未跟踪副本：`rust/perf-core` 用 N-API 提供去重/过滤，`libraryPerf.js` 有 JS 回退；打包脚本以 Windows DLL 为产物。其 `.ui-migration-spike` 是 Vue 3 compat + Electron 实验。两者都不是 Tauri 应用；未把该副本或实验改动并入主线。实施前须确认主线并冻结源码与构建产物身份。

| 层 | 当前实现 |
|---|---|
| 桌面主进程 | `src/background.js` 管理单实例、窗口、托盘、菜单、更新、平台行为；生产窗口通过 `localhost:27232` 加载静态页面，Express 代理 `/api` 到 `10754` 的 NetEase Node API。两个 HTTP 服务在 Electron 主进程内，不另起一个 Node 服务进程；`src/electron/services.js` 另启 Python 子进程，默认端口 `51230`。 |
| IPC / Preload | 主窗口未配置专用 preload；渲染器直接使用 Electron/Node。`src/electron/ipcMain.js`、`ipcRenderer.js` 处理窗口/设置/应用和媒体能力，另有 `Player.js`、标题栏、设置页、Vuex 插件等直接调用。Windows/Linux 标题栏独立。 |
| 前端 | Vue 2、Vuex 3、Vue Router 3、Vue CLI/webpack、SCSS；实际安装 Vue 2.7.16、Electron 13.6.9、Howler 2.2.4。路由已按页面拆包，部分按完整路径 `keep-alive`；音乐库已有列表和网格虚拟化以及 Cover Flow 小窗口渲染；歌单已分页。 |
| 播放 | `src/store/index.js` 创建单个 `Player` 并接入 Vuex；`src/utils/Player.js` 持有队列、曲目、模式、进度及恢复逻辑。Howler 使用 HTML5 Audio 播放 URL 或 Blob；已有切歌、缓存预取及部分错误恢复。系统媒体状态由浏览器 Media Session 或 Linux MPRIS 投影；托盘、IPC 和持久化不是独立队列的理由。销毁渲染器会失去现有音频引擎，因此关闭/隐藏与 headless 不等价。 |
| 提供方与认证 | `src/utils/request.js`（Axios，15 s 默认超时）走 Node API；`src/api/neteaseUrl.js` 走 Python HTTP，已有超时、取消和部分重试。Python 处理播放链接、登录/扫码、音质、下载及部分与 Node 重叠的元数据路由；有独立有界下载线程池，不代表所有上游请求并发受限。渲染器保有部分 Cookie（包括 localStorage），部分请求以参数传递；Python 也持久化认证资料。源码、打包 staging、既有产物中的 Python 文件要分别识别，不能互换。 |
| 数据与缓存 | electron-store 保存窗口/桌面设置；Vuex 插件与 `Player` 写 localStorage；Dexie/IndexedDB 保存二进制音频和曲目、专辑、歌词；Python 另有运行目录、文件下载和 JSON 历史记录。音频已有设置容量和按创建时间淘汰，不是访问 LRU；未见同等的元数据过期/容量约束。 |
| 平台与交付 | Linux 有本地 MPRIS、可选 OSDLyrics、托盘及全局快捷键；Windows 有托盘、标题栏和浏览器 Media Session 路径，未看到独立 SMTC Adapter。`vue.config.js` 配置 electron-builder（Windows portable/NSIS，Linux AppImage/deb 等）并打包 Python；`scripts/v86…v88` 有 Linux 原生依赖、Python staging、WSL/deb 路径。现有 GitHub Actions 是 Node 16/Yarn 的上游式流程，含按平台原生依赖、打包和 tag 发布；未显示调用本地 Linux runtime/deb 准备脚本。产物存在不等于干净 runner 可重建或可以运行。 |

## 2. 瓶颈及证据

以下按**优先验证**排序，不按尚未测得的 CPU 时间排序。

| 优先级 | 证据 | 尚未证实 / 下一步 |
|---|---|---|
| 高：启动串行 | `src/background.js:119–124,389–405` 先启动两条 API，再等待 Python promise 才建窗；`src/electron/services.js:17–43,134–207` 健康检查有名义 15 s 的轮询期限，末尾还有最终探测，并接受 200–499。两次 `ready-to-show` 处理也应收敛。 | 服务启动在关键路径可由源码确认；未测典型延迟和超时频次。分别记录服务启动、服务可用、首帧、可交互；改为窗口先可用，按功能等待正确的 readiness，不隐藏错误。 |
| 高：音频缓存启动和写入峰值 | `src/utils/db.js:53–90,93–125,197–223` 启动 `trackSources.toArray()` 读出全部二进制记录做计数；现有统计页也扫描记录。启用自动缓存后，通过 `arraybuffer` 下载整曲，另发三种尺寸的封面请求；按 ID 覆写仍增加总计数，写入与淘汰未形成统一事务。清缓存的 promise 先于各表清除完成。`Player.js:426–459,664–710` 另有 Blob 和下一首预取。 | 这是确定的 I/O 和分配路径，不是已测得的常驻泄漏。播放与缓存可能分别取流；真实重复字节量取决于请求和缓存命中。先测空/热/大缓存，改索引字节计数、受控写入、按需预取，不提前迁 SQLite。 |
| 高：生命周期积累 | `Player.js:782–800` 在 OSDLyrics 启用且有歌词时，每次追加 `saveLyricFinished` 监听，未注销也未按请求关联；历史回调可重复发送旧曲目元数据。`lyrics.vue:464–485` 有两处匿名 document 监听，销毁只清理计时器；验证反复挂载。`App.vue:24–37` 对部分路由以 `fullPath` 缓存，无 `max`；多个 ID/查询可能保留多个视图。 | 不声称已定位整机内存泄漏。用监听数量、视图保留数量、堆快照和切歌结果验证；旧响应不得更新新曲目。 |
| 中：后台更新与 GPU | `Player.js:299–310` 有 Howl 后每秒同步进度、写 localStorage，Linux 再发 IPC；不是所有系统都高频 IPC。`App.vue:60–62` 歌词采用 `v-show`；`lyrics.vue:489–494,645–663` 有时钟与 50 ms 线性歌词定位。雷达组件自身持续请求下一帧，未见独立后台暂停逻辑（`RadarBackgroundEffect.vue:841–850`），在特定歌单样式条件挂载；下载页及 About 另有轮询/动画。 | Chromium 可能节流页面，但不等于应用显式停工。Node 微基准表明歌词扫描不是已证实的主 CPU 热点；先量隐藏时的回调数量、提交帧、GPU engine、长任务，再决定动画和滤镜的优化。 |
| 待测：大列表与网络 | `TrackList.vue`、`VirtualList.vue` 已有虚拟化；`library.vue:820–835` Cover Flow 最多取 11 个候选槽位，`playlist.vue:293,508–520` 已分页。尚有整数组筛选/排序、Dexie 元数据查询的逐表筛选及两套 provider 路由。Python `music_api.py` 多处使用顶层 `requests.get/post`。 | 不能据此断言万首掉帧或连接没有复用；以 10k 夹具、DOM 数、实际帧时间、连接复用和请求去重 trace 判断。未证实有无界线程/进程增长，不建议再起通用服务。 |

## 3. Electron 与 Tauri：决策

**保留 Electron 为现运行基准和回退路径；Tauri 2 只进入可抛弃的双平台原型，不作为已批准迁移。** Electron 13 已不在上游支持范围，若继续作为交付路径，应在基线及窄 preload 完成后单独验证受支持的版本，不能无限冻结旧运行时。Tauri 官方依赖 Windows WebView2 / Linux WebKitGTK 4.1；复用 Vue 页面可行，但不能直接搬运现有打包产物：生产 HTTP origin、Node IPC、权限、存储 origin 和系统媒体行为均有差异。Tauri 可以避免捆绑 Chromium，但还会产生系统 WebView 进程；目前不能证明整机内存、启动或功耗收益。若继续保留两个 HTTP API/sidecar，原型必须注明；不能用无后端空壳对比完整 Electron。

| 方案 | 收益 | 成本 / 判断条件 |
|---|---|---|
| Electron 定向优化 | 复用完整功能，容易隔离启动、缓存、调度瓶颈并 A/B | 仍有 Chromium 多进程内存和升级成本；若优化后达预算且 Tauri 优势不足，继续保留。 |
| Tauri 2 + 原 Vue UI | 最小权限 capabilities，减少捆绑体积，有机会缩小常驻占用 | Windows 10/11 和 Linux GNOME/KDE/Niri 的真实 WebView/会话全部要验；需验证拖拽、焦点/DPI、CSS/WebGL、MP3/FLAC/AAC、MV、登录、可用性和后台媒体。仅已通过的功能可宣布支持。 |
| Electron + 既有 Rust N-API | 可直接复核局部过滤/去重实验 | 不解决启动、WebView 或音频生命周期。只有跨 N-API 数据转换后的端到端 A/B 命中热点，且 Linux 构建完成，才考虑纳入。 |

原型验收前，不升级 Vue、不删除 Electron、不移动实际用户目录。先用脱敏夹具验证本地 UI、单一播放、正常剪贴板/下载路径和窗口管理，再接入等价 provider。Windows 验 SMTC 和系统媒体键；Linux X11 与 Wayland 分开，核对 MPRIS/playerctl/Waybar、托盘、休眠及设备热插拔。Wayland 的 OSDLyrics/浮层、窗口定位及全局快捷键接受能力检测后的明确降级，不靠关闭沙箱来补齐。

## 4. 复用与必须改造

- **直接复用**：Vue 页面、主题、交互、可见动画、路由拆包、现有虚拟列表/渐进图片、歌词解析、队列语义、Electron 托盘/MPRIS 行为和稳定 provider 端点；Howler 与现有缓存格式作为过渡与对照。继续保留下载、音质、登录、歌词/翻译和已有媒体行为，不把它们视作可省去的基线成本。
- **必须改造的接口**：窄 `DesktopBridge` 将 Electron/平台类型、文件操作和权限放在 Adapter 内，不做任意 IPC 透传；为 Player 抽出一个控制/事件接口，当前 `Player` 先保有唯一所有权，切换 engine 后再把所有权交给应用核心，UI/托盘/MPRIS 只投影。曲目代次或请求 ID 保证切歌、恢复与异步返回的顺序。
- **必须改造的实现**：启动 readiness、缓存计账与淘汰、后台可见性/订阅、Provider 认证与错误处理。暂不要求替换 Vuex、数据库或所有 Node/Python 接口。`src/background.js` 目前显式禁用部分隔离并启用 Node；在保留 Electron 的同时迁至最小 preload、隔离/sandbox、CSP、输入/发送方校验。审查 Loopback 服务绑定和身份校验（Node API 的启动调用未显式指定 host，依赖实现回退为空），避免 Cookie 从参数、响应或日志泄漏。发布流程内有内联共享凭据配置，发布前移出前端并评估轮换；不在报告中复述值。安全与版权审查不因性能收益而跳过。

## 5. 选型原则

| 模块 | 建议 |
|---|---|
| Provider / HTTP | 保留现有端点作契约对照，先集中超时、取消、同请求去重、限流、重试和带 TTL 的地址缓存；只对安全可重试请求启用退避。Tokio + Reqwest/Rustls + Serde 作为 Rust 候选；`ncm-api-rs` 需逐端点验证登录、授权、音质、错误、下载及许可证，先不引依赖。现有替代音源不得用于绕过付费、版权或访问控制。 |
| 音频 | 保留 Howler。对照原型用 Symphonia 解码、CPAL 输出；可用 Rodio 验证播放接口，但其解码/输出不等同于 HTTP streaming。异步 Range/重连和拉流、解码与有限 PCM 缓冲分开；回调只消费准备好的帧，不等网络/I/O/锁或大分配。验证 MP3/FLAC/AAC 容器、非 Range 回退、seek、预取、恢复、设备变化和无损保真。若自行管线代价过高，再对比 GStreamer（插件/打包代价）与 libmpv（分发、许可证及集成代价）。 |
| 存储 | 先修 Dexie 计账和容量；当查询/索引或共享持久化确有收益时才引 SQLite，音频/封面文件存储与索引分开，提交成功才更新计数。导入前关闭旧进程并完整备份，迁移走新目录、可重跑、校验条数/哈希和权限；失败保留原数据和旧版本，凭据使用系统安全存储或提示重新登录，不在两进程间共享写入。 |
| 平台 / 交付 | Linux MPRIS、Windows SMTC 各是 Adapter；Rust 侧用 tracing，限制日志中认证/签名 URL。CI 以 Windows/Linux 原生 runner 验证固定依赖的可重建产物，明确安装器签名与许可证清单；真实桌面兼容性不能由打包 job 代替。 |

## 6. 分阶段计划与关卡

| 阶段 | 内容与放行条件 |
|---|---|
| 1 · 当前 | 源码审计、局部测量已记录；**整机基线尚未建立**。先确认主线快照、可运行环境与基准批准，完成基线后才进入 Phase 2。 |
| 2 | Electron 做单变量 A/B：启动、缓存计账/写入、监听回归、后台热点分别提交；启动和缓存失败可观测，UI/音质不变，逐项回退。 |
| 3 | 窄 DesktopBridge + Electron preload；先迁单一窗口/媒体能力，再覆盖播放、网络/文件、持久化、通知、托盘、快捷键、更新与能力检测；禁用宽 Node 权限前验证等价行为。 |
| 4 | Tauri 2 最小原型，两平台同场景对照；若重要功能降级、资源无实质收益或分发不可持续，停止壳迁移，保留 Phase 2/3 收益。 |
| 5–6 | 逐项迁 Provider/缓存/存储/应用核心，按需引依赖；独立音频按契约与故障注入验证，与 Howler 并存但每次只有一个播放所有者。 |
| 7–8 | 前台视觉不变；后台停止装饰性动画、歌词滚动并降低进度同步，保留音频和系统媒体。仅在独立 engine 验收通过后验证释放窗口并恢复页面；平台不能安全释放时保留轻量隐藏窗口，不称为 headless。随后完善平台能力降级与安装。 |
| 9–10 | 双平台功能矩阵、8 h 压测、交付/回滚演练、性能前后报告；发布新版本前保留旧产物和数据备份，只有验收通过才清理旧架构。 |

重点阻断发布的风险：音质或文件访问语义变化、快速切歌时乱序、下载/登录数据不可回退、旧 Electron 安全默认及本地 HTTP 的权限、WebKitGTK 编解码和 Wayland 桌面差异。性能目标、未测项目、整机口径及接受规则见 [PERFORMANCE.md](PERFORMANCE.md)。

外部依据：Electron 官方安全检查表及版本支持策略；Tauri 2 官方 prerequisites、capabilities 与分发文档；freedesktop.org MPRIS Player 规范与 XDG Desktop Portal GlobalShortcuts；Rodio 官方 Decoder 文档。平台与运行时实际表现仍需按本报告的矩阵验收。
