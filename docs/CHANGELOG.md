# 变更记录

## 2026-12-05 · 未发布

- UI 建窗不再等待 Python readiness；记录启动里程碑，Node 显式使用 loopback。
- 增加有界音频缓存及事务 LRU；保留原缓存可回退读取，减少冗余请求和进度写入。
- 切歌世代防止旧歌词、音源和 OSDLyrics 覆盖新曲目；隐藏视图暂停动画。
- 底栏封面打开新版 AppleNowPlaying，可在设置启用旧版；复用固定上游的解析和背景实现。
- 隔离 Last.fm 授权窗口，Windows 卸载不主动删除应用数据；新增 Docker 构建/冒烟框架和 Windows 安装验证脚本。
