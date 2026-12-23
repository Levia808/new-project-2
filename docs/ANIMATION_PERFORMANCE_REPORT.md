# Aria 动效性能与依赖评估报告 (`ANIMATION_PERFORMANCE_REPORT.md`)

## 1. 渲染与合成性能优化策略

1. **合成器优先属性**：
   - 全屏遮罩入场/退场（`App.vue` `.slide-up`）、封面 Crossfade（`NowPlaying.vue`）、元信息过渡、歌词当前行位移均限定在 `transform`（`translate3d` / `scale`）与 `opacity` 上执行，不触发布局重排（reflow）与高频大面积重绘。
   - 歌词列表禁用原生滚动条，改用 CSS `mask-image` 渐隐遮罩。
2. **单一数据源与统一动画循环**：
   - `NowPlaying.vue` 维护单一 `this.frame` `requestAnimationFrame` 调度入口：在 `eco` 模式暂停或页面不可见（`document.hidden`）时不保留空转 RAF。
   - 逐字歌词 `--fill` 仅在行切换或歌词可见且播放中时更新，并缓存当前行 `.anp-word` 节点集合（`this.wordNodes`），仅在值变化时写入 `style.setProperty('--fill', ...)`，避免每帧重复查询 DOM。
3. **Canvas2D 流体背景低开销设计**：
   - `AppleNowPlayingFluidBackground` 在低分辨率离屏画布（`edge`: `288` / `448` / `640`）绘制并由 GPU 合成放大；调色板采样在 `setCover` 时一次性完成于 `48×48` 小画布。
   - 跨曲目颜色过渡在 `650ms` 内完成插值后自动将 `this.transitioning` 置为 `false`，当处于 `static` / `eco` 模式下不维持持续帧循环。
4. **生命周期清理**：
   - `NowPlaying.vue::beforeDestroy` 严格释放：`cancelAnimationFrame(this.frame)`、`clearTimeout(this.followTimer)`、`resizeObserver.disconnect()`、移除 `visibilitychange`/`fullscreenchange`/`keydown`/`matchMedia` 监听、调用 `this.motionController.dispose()` 与 `this.fluid.stop()`（将 Canvas 宽高归零释放显存）。

## 2. 新增依赖与许可证清单

本次 UI 重构与动效系统**未引入任何第三方 npm 运行时依赖**：

| 项目 | 变更 | 许可证 | 说明 |
|---|---|---|---|
| `src/utils/motionController.js` | 自研新增（~175 行） | 同项目仓库 | 基于原生 Web Animations API 与 `requestAnimationFrame`，零体积开销，无 Vue 3 依赖冲突，完全兼容 Electron `sandbox: true` + `contextIsolation: true`。 |
| `src/assets/css/tokens.scss` | 自研新增 | 同项目仓库 | 纯 CSS Custom Properties 与 Sass 变量，构建期编译，无运行时负担。 |

未引入 GSAP / Motion One / Element UI 等大型外部包，因此不存在新增第三方许可证合规风险或包体积膨胀。

## 3. 构建产物基准观察

- 执行生产构建（`vue-cli-service build`）：全部入口与异步 chunk 均正常编译通过，其中 `aria-now-playing` 样式 chunk 约为 `10.92 KiB`（gzip `2.71 KiB`），`index` JS 主包维持在 `183.75 KiB`（gzip `56.08 KiB`）量级，未出现显著包体膨胀。
- 实测渲染进程隔离夹具 `tests/v91_20261205_renderer_fixture_check.js` 在 Electron 45.6.1 下启动并完成全部断言。
- 注：真实长时播放场景（完整 1080p/4K 窗口下连续 30 分钟播放与 GPU 内存曲线）未在本次非交互环境中运行真实硬件采样，仅通过隔离夹具与构建检查验证无结构性泄漏。
