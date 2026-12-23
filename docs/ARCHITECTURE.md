# 架构检查点

```text
Vue 2 / Vuex ── App 懒加载单一播放视图 ── Playback Adapter ── 现有 Player / Howler
                                              │
                                       网易云 Provider / Dexie
                                              │
Electron 主进程 ── UI HTTP 宿主 ── Node Provider / Python sidecar
     └── 窗口 / 托盘 / IPC / Linux MPRIS
```

当前只将渲染和播放边界解耦，音频、队列、时钟仍由现有 Player 持有。逐字歌词和背景模块不依赖 Electron 或 BetterNCM。Sidecar 按服务状态启动和关闭；新缓存与旧数据库兼容。桌面 preload 与严格 IPC/CSP 边界还未建立，见 [SECURITY](SECURITY.md)。继续使用 Electron 是为避免在音频和 UI 稳定性尚未验证前同时迁移运行时；不把 Rust/Tauri 实验视为当前交付条件。
