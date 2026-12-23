# Aria 全局 UI 与动效回归测试报告 (`ANIMATION_REGRESSION_REPORT.md`)

## 1. 测试执行摘要

测试环境：Windows x64 / Node `v24.11.1` / Electron `45.6.1` / 项目路径 `YesPlayMusic-src/YesPlayMusic-master`。

| 检查项 | 执行命令 / 范围 | 结果 | 备注 |
|---|---|---|---|
| 全量生产构建 | `vue-cli-service build` | **通过** | 零编译错误，全部路由视图与组件打包成功（临时验证目录已清理） |
| 动效打断与状态接管单元测试 | `tests/motion-interruption.test.js` (4 tests) | **4/4 通过** | 覆盖连续 5 次切歌 Latest State Wins、手动滚动打断与恢复、流体背景跨曲目插值打断、取消/`reduced-motion`/`dispose` 清理 |
| Electron 隔离渲染进程实测 | `tests/v91_20261205_renderer_fixture_check.js` | **通过** | 在真实 Electron `BrowserWindow` (`sandbox: true, contextIsolation: true`) 中通过 `cacheTest`, `parseTest`, `pageTest` |
| 桌面 IPC 与安全边界 | `tests/desktop-ipc.test.js` (4 tests) | **4/4 通过** | Preload 白名单、窗口销毁清理、Sender 校验未受 UI 重构影响 |
| 网关信任与后端打包 | `tests/local-api-trust.test.js` + `tests/packaged-backend.test.js` (4 tests) | **4/4 通过** | 本地 API 信任边界与后端路径解析正常 |
| 顶部导航液态滑块契约 | `tests/v8_20260628_nav_liquid_segment_check.js` | **通过** | 保留横向胶囊导航、路由驱动、`下载` 入口与 `liquid-slider` |
| 基线已有检查说明 | `tests/v73`, `tests/v75` | 历史基线已失效（非本次引入） | 仓库原有 `RadarBackgroundEffect` / `library.vue` 在重构前已迭代为 Plasma/`img-fx`，原有静态文本断言不再匹配，本次未破坏其现有功能 |

## 2. 本次修改与新增文件清单

### 新增文件
- `YesPlayMusic-src/YesPlayMusic-master/src/assets/css/tokens.scss` — 全局色彩、字体、间距、圆角、阴影及动效 Token（Light `#F7F7F8` + Dark `#14131A` 深灰紫 + Accent `#E94E62`）
- `YesPlayMusic-src/YesPlayMusic-master/src/utils/motionController.js` — 统一可打断动效管理器与单 RAF 平滑滚动控制器
- `YesPlayMusic-src/YesPlayMusic-master/tests/motion-interruption.test.js` — 动效打断、回退、流体背景插值与生命周期测试
- `YesPlayMusic-src/YesPlayMusic-master/aria-redesign-demo.html` — 独立交互式前端重构预览 Demo
- `docs/MOTION_DESIGN_SYSTEM.md`、`docs/ANIMATION_INTERRUPTION_REPORT.md`、`docs/ANIMATION_PERFORMANCE_REPORT.md`、`docs/ANIMATION_REGRESSION_REPORT.md`

### 核心样式与交互重构文件
- 全局壳层与基础组件：`src/assets/css/global.scss`, `src/assets/css/slider.css`, `src/assets/css/nprogress.css`, `src/utils/common.js`, `src/App.vue`, `src/components/Navbar.vue`, `src/components/Win32Titlebar.vue`, `src/components/LinuxTitlebar.vue`, `src/components/Player.vue`, `src/components/Modal.vue`, `src/components/Toast.vue`, `src/components/ContextMenu.vue`, `src/components/Cover.vue`, `src/components/CoverRow.vue`, `src/components/PageTabs.vue`, `src/components/ButtonIcon.vue`, `src/components/ButtonTwoTone.vue`, `src/components/DailyTracksCard.vue`, `src/components/FMCard.vue`, `src/components/TrackList.vue`, `src/components/TrackListItem.vue`, `src/components/Scrollbar.vue`, `src/components/MvRow.vue`
- 业务视图：`src/views/home.vue`, `src/views/explore.vue`, `src/views/library.vue`, `src/views/search.vue`, `src/views/playlist.vue`, `src/views/album.vue`, `src/views/artist.vue`, `src/views/downloads.vue`, `src/views/settings.vue`, `src/views/login.vue`, `src/views/mv.vue`, `src/views/newAlbum.vue`, `src/views/next.vue`, `src/views/dailyTracks.vue`
- 全屏播放器：`src/views/appleNowPlaying/NowPlaying.vue`, `src/views/appleNowPlaying/fluidBackground.js`

## 3. 尚未完成 / 需实机验收项及回滚方式

### 需在目标桌面环境人工复核项
1. **端到端真实网络与登录流程**：本次未连接线上网易云账号与 Python 本地后端进行真实音频播放、下载队列推进、MPRIS、Discord Presence 与全局快捷键联调。
2. **Linux Electron 原生窗口缩放与全屏**：`NowPlaying.vue` 保留了 `requestFullscreen` 异常捕获与 `Escape` 退出的安全降级，但需在目标 Linux 桌面（X11/Wayland）安装包中确认窗体管理器全屏行为。
3. **浅色/深色全页面视觉巡检**：如 `settings.vue` 中深层子面板或 `about.vue` 特效卡片等细粒度子块沿用了原有组件结构，建议在真实窗口缩放到最小宽度（`768px`）与 `1440px+` 下逐页走查一遍。

### 回滚方式
- 本次重构未修改 `Player.js` 音频内核、Store 数据结构、API 合约、Preload/IPC 白名单及持久化格式。
- 若需回退全屏播放器至旧版，用户可直接在设置中开启 `legacyNowPlaying` 切换回 `src/views/lyrics.vue`，或通过 `git checkout -- YesPlayMusic-src/YesPlayMusic-master/src/` 恢复任意单文件视觉样式而无数据迁移副作用。
