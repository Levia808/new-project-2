# AppleNowPlaying 移植 · 2026-12-05

- 上游：<https://github.com/Cellophane233/AppleNowPlaying>，作者 cello。
- 固定 revision：`fe69a72c1e7e5fac73ed4c19f20603d1dea11665`，插件 `0.5.67`。本地从固定提交读取代码，Aria 构建不会拉取上游 HEAD。
- 上游原版为 BetterNCM 插件（manifest 要求 BetterNCM ≥ 1.0.0、原宿主 ≥ 3.1.41），`build.py` 负责组成插件 `main.js`/vendor 包；Aria 不执行该脚本、插件代码、注入或 Windows PowerShell。直接复用部分由现有 Vue CLI 打包。

| 文件 | 来源与修改 |
|---|---|
| `nativeLyrics.js` | 从 `playing.js` 移植原生 LRC/YRC 解析及歌词侧轨对齐，增加播放时间二分查找，解析保留上游的逐字覆盖率回退。 |
| `fluidBackground.js` | 复用 `playing.js` 中的 Canvas2D 流体背景、封面分块取色、radial stamps 与动画。播放页显式给出尺寸、质量和频率，持有可暂停的 RAF；跨域取色失败回退中性配色。 |
| `upstream-layout.css` | 保留 `playing.css` 的封面、元数据、排版选段；Aria 提供 Vue 布局、歌词、交互和媒体查询。 |
| `NowPlaying.vue` / `playbackAdapter.js` | 同一个 Vuex Player 提供时间、队列和控制；不建第二个 Howl。只在播放页打开时订阅，队列只按当前页读取曲名。视图可切换 Eco（静态）、Balanced（流体上限 30 FPS，默认）、High（流体上限 60 FPS），可选模糊封面、静态流体或纯色；以上是配置上限，不是实测 FPS。无歌词以封面和控制为主。旧视图经设置切换，独立懒加载。 |

逐字歌词走现有 NetEase Provider `/lyric/new`，不可用时尝试 `/lyric`；云盘沿用既有分支。未引入外部 QQ、TTML、AMLL 服务和第三方隐私数据传输。`ext-lyric-data.js`、`ext-lyric-view.js`、`vendor/extspotify` 没有复制进 Aria；代码中未使用上游字体、图片、SVG、生成产物或其他资源。保留括号和声的右侧布局、逐行文本翻译与罗马音；不等同完整 TTML 对唱、音译分词动画或外部歌词匹配。高级 AMLL 动画、音频律动、细粒度字体配置及普通歌单重排序未移植；可排序、删除的是 Player 的优先待播队列。所有视图功能仍待真实桌面验收。

原文件片段有作者/提交归属和 SPDX 注释，原始 `LICENSE` 随源码保存，参见 [第三方许可及发布关卡](THIRD_PARTY_LICENSES.md)。

## Phase 3 固定上游对照

本轮从本地 checkout 复核完整提交为 `fe69a72c1e7e5fac73ed4c19f20603d1dea11665`，继续使用 0.5.67，不拉取新版本。

| 范围 | 上游 | Aria 当前实现 | 验收 / 差异 |
|---|---|---|---|
| 布局、全屏、进出场 | `playing.css` 响应式布局，`playing.js` 共享封面过渡与 reduced-motion 回退 | 复用上游封面和排版样式；Vue 宿主控制开合/全屏 | 共享封面过渡未移植；视觉、缩放和全屏实测 NOT RUN。 |
| 流体与封面 | `playing.js` Canvas2D、取色、静态/动态背景 | 使用对应 Canvas2D 方案、取色和分档；本轮拆开选项监听，改歌词偏移或译文不再重建渐变贴图 | 视觉和帧预算 NOT RUN。 |
| 歌词 | `playing.js` 原生歌词；`ext-lyric-data.js` 音译对齐；`ext-lyric-view.js` 及 `vendor/extspotify` 扫光、上下浮动和间奏 | 原生 LRC/YRC 部分直接复用，用 Player 的时钟更新字效；翻译/罗马音文本 | 字级时间源码测试 PASS；真实渲染夹具 BLOCKED；音译分词、间奏及完整对唱动画未移植。 |
| 控件、队列、宿主 | 上游 `playing.js` 通过插件 API/宿主 DOM 操作 | Aria Adapter 读写原 Player；明确区分待播优先队列排序和普通列表跳播 | 普通歌单排序及原宿主交互不等价；安装后验收 NOT RUN。 |

没有新增 `extSpotify`、宿主注入、第三方字体或外部歌词来源；发布许可义务仍不等同于源码内存在 LICENSE。

## Phase 4 真实渲染夹具（2026-12-05）

上游仍为 0.5.67，完整 SHA `fe69a72c1e7e5fac73ed4c19f20603d1dea11665`。Electron 13.6.9 首次夹具发现按字高亮 DOM 尚未渲染时缓存空节点；等待 Vue 更新且不缓存节点数量不匹配的结果后，在 13.6.9 与 45.6.1 上通过。截图 `release/screenshots/windows/aria-electron-45.6.1-fixture.png` 来自独立夹具，非安装包运行或上游完整视觉验收。歌词/背景与真实音频、播放控件全量回归及许可分发仍待验收。

## Phase 5 WSLg 工件运行

AppImage 标准 FUSE 启动和 DEB 提取载荷分别执行了播放页运行检查；AppImage 截图是同一哈希实际工件的 Vue 界面，歌词及歌曲是隔离合成夹具，不是上游或真实账号截图。试验覆盖范围及 UI 差距见 [对照报告](../release/phase5/reports/APPLE_NOW_PLAYING_COMPARISON.md)。上游真实 UI、Windows 安装后截图、设备渲染和许可审查仍不能判定通过。
