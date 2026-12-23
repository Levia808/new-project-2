# Aria 全屏播放器动画打断与接管报告 (`ANIMATION_INTERRUPTION_REPORT.md`)

## 1. 动画状态管理机制

核心调度器位于 [motionController.js](file:///c:/Users/27418/Documents/New%20project%202/YesPlayMusic-src/YesPlayMusic-master/src/utils/motionController.js)，结合 [fluidBackground.js](file:///c:/Users/27418/Documents/New%20project%202/YesPlayMusic-src/YesPlayMusic-master/src/views/appleNowPlaying/fluidBackground.js) 与 [NowPlaying.vue](file:///c:/Users/27418/Documents/New%20project%202/YesPlayMusic-src/YesPlayMusic-master/src/views/appleNowPlaying/NowPlaying.vue) 实现统一的 **Latest State Wins** 机制：

1. **命名通道与代际令牌 (`channel + generation`)**：
   - 每个独立动效通道（`coverIn`、`coverOut`、`trackMeta`、`overlay` 等）维护单调递增的 `generation` 与当前 `Animation` 引用。
   - 当新动画触发时，先调用 `cancelChannel(channel)`：通过 `anim.commitStyles()` 将当前视觉帧的中间属性固化，再 `anim.cancel()` 取消旧动画，避免回弹或瞬移。
   - 异步回调（如 `coverOut` 淡出完成清空 `outgoingCoverUrl`、或 `loadLyrics` 网络返回）均校验 `isCurrentGeneration` / `lyricRequest`，过期回调绝对不会覆盖最新状态。

2. **统一可打断滚动控制器 (`scrollTo` + `interruptScroll`)**：
   - 不依赖浏览器 `scrollTo({ behavior: 'smooth' })` 的黑盒平滑，改由单一 `requestAnimationFrame` 插值驱动。
   - 每次调用 `scrollTo` 先递增 `scrollGeneration` 并取消旧 RAF，直接读取容器当前实时 `scrollTop` 作为起点向目标平滑推进。
   - 用户触发 `wheel`、`touchstart` 或 `pointerdown` 时，`holdFollow()` 立即调用 `interruptScroll()` 让出滚动控制权，并开启 `3500ms` 静默计时器；恢复后从用户停留位置平滑接管回到当前歌词行。

## 2. 重点场景打断策略

| 场景 | 打断与接管行为 | 相关实现 |
|---|---|---|
| 连续快速切歌（5 首） | `coverIn` / `coverOut` / `trackMeta` 通道立即提交当前视觉中间态并取消旧动画，`lyricRequest` 令牌丢弃旧歌词响应 | `NowPlaying.vue::onPlayback`, `motionController.js` |
| 切歌过程中背景过渡 | `fluidBackground.setCover()` 捕获当前正在插值中的实时 `currentPalette` 作为新 `fromPalette`，连续向新目标色板插值（650ms） | `fluidBackground.js::setCover`, `draw()` |
| 歌词自动滚动中手动滚动 | `holdFollow()` 立即取消 `activeScrollRaf` 并保持用户位置，直到停止交互 3.5s 或点击「恢复歌词同步」 | `NowPlaying.vue::holdFollow`, `resumeFollow` |
| 播放中连续暂停/恢复 | `syncClock()` 仅读取 `playbackAdapter.getPosition()` 单一数据源；暂停时停止高频帧推进，逐字 `--fill` 精确冻结，恢复后无缝延续 | `NowPlaying.vue::syncClock`, `scheduleFrame` |
| 快速拖动进度条 / 点击歌词 Seek | Seek 时立即取消 `followTimer`，以新音频时钟重算当前行与 `--fill`；不残留旧追赶动画 | `NowPlaying.vue::seek`, `seekLyric` |
| 全屏进入尚未完成即退出 | `App.vue` `.slide-up` 使用纯 `transform + opacity` CSS transition，Vue 切换 `showLyrics` 时浏览器原生从当前矩阵反向过渡；`Escape` 不受动画阻塞 | `App.vue`, `NowPlaying.vue::onKeydown` |
| 页面隐藏/后台切换 | `visibilitychange` 触发时立即 `cancelAnimationFrame(this.frame)`、清零 `this.frame` 并中断滚动 RAF；回到前台后立即同步最新位置 | `NowPlaying.vue::onVisibility` |

## 3. 验证结果（2026-12-12）

- `tests/motion-interruption.test.js`（Node test runner）：
  - `Scenario 1 & 2`（连续 5 首切歌 Latest State Wins，旧动画全部 `cancelled=true` 且 `committed=true`，仅第 5 首完成回调生效）：**通过**
  - `Scenario 3 & 4`（手动滚动立即打断 RAF 并保留用户位置，恢复后从当前 `scrollTop` 平滑回归）：**通过**
  - `Scenario 9`（流体背景插值中途切歌，从中间色板连续过渡至新色板并在 `stop()` 时释放画布）：**通过**
  - `Scenario 5, 6, 7, 8, 10`（反向取消、`prefers-reduced-motion`、及 `dispose()` 清理所有动画与 RAF）：**通过**
- `tests/v91_20261205_renderer_fixture_check.js`（真实 Electron 45.6.1 隔离渲染进程）：
  - `pageTest` 验证 `NowPlaying.vue` 在 Electron Chromium 中的实时逐字 `--fill`（`100%,20%`）、暂停零 RAF、`[data-line]` 点击跳转、`.anp-play` 控制、`visibilitychange` 停帧与前台恢复、卸载释放 Canvas 宽度为 `0`：**全部通过 (`failures: []`)**。
