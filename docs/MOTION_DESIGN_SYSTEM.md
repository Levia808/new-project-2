# Aria Motion Design System (`MOTION_DESIGN_SYSTEM.md`)

> 适用范围：Aria Desktop (Vue 2.6.11 + Electron 45.6.1)，重点覆盖全局 Design System 与全屏播放器（`NowPlaying.vue`）。

## 1. 动效设计原则

- **物理连续性**：状态变化从当前视觉快照（位置、透明度、缩放、调色板 RGB）连续过渡至目标状态，不闪断、不复位。
- **克制与信息优先**：参考 macOS / Apple Music 的运动语言，只对交互反馈与焦点转移施加速率合理的微动效，避免弹性过冲和装饰性抖动。
- **Latest State Wins**：用户连续操作永远优先于进行中的动画；新状态立即接管并取消旧动画。
- **业务与动效解耦**：播放状态、队列与进度条均由 `store.state.player` 与 `playbackAdapter.js` 唯一持有，动画层只订阅不反写业务状态。

## 2. 全局动画 Token 体系

集中定义于 [tokens.scss](file:///c:/Users/27418/Documents/New%20project%202/YesPlayMusic-src/YesPlayMusic-master/src/assets/css/tokens.scss) 与 [motionController.js](file:///c:/Users/27418/Documents/New%20project%202/YesPlayMusic-src/YesPlayMusic-master/src/utils/motionController.js)：

| Token | 默认时长 | 对应缓动 | 适用场景 |
|---|---|---|---|
| `--motion-dur-hover` | `130ms` | `ease` / `--motion-ease-switch` | 按钮 Hover / Active 按压缩放、列表行焦点 |
| `--motion-dur-icon` | `160ms` | `--motion-ease-enter` | 图标切换、Popover/Dropdown、Toast 显隐 |
| `--motion-dur-lyric-glow` | `200ms` | `--motion-ease-switch` | 歌词高亮、辉光与上下文亮度层级切换 |
| `--motion-dur-lyric-line` | `320ms` | `--motion-ease-enter` | 歌词行切换位移、自动跟随滚动、元信息进场 |
| `--motion-dur-cover` | `440ms` | `--motion-ease-enter` / `--motion-ease-exit` | 全屏专辑封面双层交叉淡入淡出（Crossfade） |
| `--motion-dur-bg` | `650ms` | `easeOutCubic` | 全屏流体背景色板跨曲目平滑插值 |
| `--motion-dur-overlay` | `420ms` | `--motion-ease-enter` | 全屏播放页进入展开 |
| `--motion-dur-layout` | `360ms` | `--motion-ease-switch` | 全屏播放页退出收起、布局容器状态切换 |

### 缓动曲线定义

- **常规进入 (`--motion-ease-enter`)**：`cubic-bezier(0.22, 1, 0.36, 1)` — 快速响应启动，柔和减速落位。
- **常规退出 (`--motion-ease-exit`)**：`cubic-bezier(0.4, 0, 1, 1)` — 干脆离场，不拖沓。
- **状态切换 (`--motion-ease-switch`)**：`cubic-bezier(0.2, 0, 0, 1)` — 双向切换与可打断反向动画。
- **错峰 (`--motion-stagger-step`)**：`36ms`（受控用于多段入场，不全局滥用）。

## 3. 全局色彩与界面 Token 对齐

为使动效在不同主题下保持一致的对比度与层级，已在 `tokens.scss` 统一双主题色板（保留旧有 CSS 变量名向下兼容）：

- **浅色主题**：Canvas `#F7F7F8` / Surface `#FFFFFF` / Subtle `#EFEFF2` / Primary Text `#252630` / Secondary Text `#858994` / Accent `#E94E62`
- **深色主题（深灰紫色系）**：Canvas `#14131A` / Surface `#1C1A24` / Elevated `#23212E` / Primary Text `#F3F2F7` / Secondary Text `#9A97A8` / Accent `#E94E62`

## 4. 无障碍与降级支持 (`prefers-reduced-motion`)

- CSS 层：`@media (prefers-reduced-motion: reduce)` 将所有 `--motion-dur-*` 收敛至 `1ms`，并在 `NowPlaying.vue` 禁用滚动平滑和冗余关键帧。
- JS 层：`motionController.setReduced(true)` 启用时，`animate()` 直接同步最终样式，`scrollTo()` 立即就位而不启动 `requestAnimationFrame`，`fluidBackground` `fps` 降为 `0`（仅静态渲染与单步色彩切换）。
