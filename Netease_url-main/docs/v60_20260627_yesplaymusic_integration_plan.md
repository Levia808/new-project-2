# v60_20260627 YesPlayMusic 集成计划

## 目标

以 `qier222/YesPlayMusic` 为播放器和桌面端基础，把本项目现有的网易云会员解析、下载、ffmpeg 元数据写入、Cookie 复用和失败诊断能力接入，交付完整第三方播放下载器。

## 当前阻碍

当前环境无法连接 GitHub：

```text
fatal: unable to access 'https://github.com/qier222/YesPlayMusic.git/':
Failed to connect to github.com port 443
```

所以本轮不能直接修改 YesPlayMusic 源码。已经先产出可移植适配层：

- `tools/yesplaymusic-adapter/v1_20260627_netease_url_client.js`
- `tools/yesplaymusic-adapter/v1_20260627_download_button_patch.md`

## 已确认本项目能力

- `/song/url/v1`：网易云播放直链解析，支持会员音质、降级诊断。
- `/song/detail`：歌曲详情，封面字段已补强。
- `/download`：同步下载音频文件，支持返回本地文件路径。
- `/api/download-task`：后台下载任务。
- `/api/download-history`：下载历史和任务状态。
- `/api/member-cookie`：保存和复用 Cookie/MUSIC_U。
- `music_downloader.py`：负责下载、格式识别、ffmpeg 元数据与封面写入。

## 集成架构

```mermaid
flowchart LR
  A["YesPlayMusic Vue UI"] --> B["src/api/netease-url-client.js"]
  B --> C["Local Netease URL Flask Service"]
  C --> D["music_api.py: url/detail/lyric"]
  C --> E["music_downloader.py: download + ffmpeg metadata"]
  C --> F["runtime/config/cookie.txt"]
```

## 分阶段落地

### P1：播放解析接管

- 在 YesPlayMusic 中新增 `src/api/netease-url-client.js`。
- 修改播放 URL 获取逻辑：
  - 优先调用本项目 `/song/url/v1`。
  - 失败时显示本项目返回的 `message`、`failure_summary`、`diagnostics`。
  - 不静默切回低音质，除非用户明确选择允许降级。

### P2：下载功能

- 在歌曲菜单增加“下载当前音质”。
- 调用 `/api/download-task`，显示排队、下载中、完成、失败。
- 新增下载历史页或侧栏入口，读取 `/api/download-history`。
- 完成后通过 Electron `shell.showItemInFolder` 打开本地文件。

### P3：Cookie 与会员音质

- 在设置页增加 Cookie/MUSIC_U 输入。
- 调用 `/api/member-cookie` 保存。
- 启动时调用 `GET /api/member-cookie`，Cookie 有效时不再扫码。
- 音质选择使用 `/api/info` 中的 `quality_profiles`。

### P4：桌面端服务启动

- 在 YesPlayMusic Electron `background.js` 中：
  - 探测 `http://127.0.0.1:51230/health`。
  - 如果未运行，启动本项目 `main.py`。
  - 打包时把 Python、`.venv`、`main.py`、`music_api.py`、`music_downloader.py` 纳入 resources。

## 验收标准

- YesPlayMusic 可以播放本项目 `/song/url/v1` 返回的 URL。
- 下载按钮可以下载当前歌曲并写入元数据/封面。
- 会员 Cookie 保存一次后，失效前无需再次扫码。
- 无会员权限、音质降级、网络失败都会显示明确原因。
- 下载历史中能看到完成文件路径、音质、大小、失败原因。

## 未完成项

- 还未直接修改 YesPlayMusic 源码，因为上游仓库无法克隆。
- 还未跑 YesPlayMusic 的 Electron 真实运行验证。
