# v1_20260627 YesPlayMusic 下载/解码接入补丁说明

目标：在 `qier222/YesPlayMusic` 的 Vue/Electron 外壳中复用本项目的网易云解析、会员 Cookie、下载和 ffmpeg 元数据写入能力。

## 集成边界

- YesPlayMusic 继续负责播放器 UI、歌单、搜索、播放队列。
- 本项目作为本地解析服务运行，默认地址 `http://127.0.0.1:51230`。
- YesPlayMusic 前端只调用 `tools/yesplaymusic-adapter/v1_20260627_netease_url_client.js`，不要在 Vue 组件里直接拼后端 URL。

## 必接接口

- `POST /song/url/v1`：解析播放直链，参数 `{ id, level }`。
- `POST /download`：同步下载并返回本地文件信息，参数 `{ id, quality, format: "json" }`。
- `POST /api/download-task`：创建后台下载任务，参数 `{ id, quality }`。
- `GET /api/download-history`：读取下载历史与任务状态。
- `POST /api/member-cookie`：保存 `MUSIC_U` Cookie。
- `GET /api/member-cookie`：启动时复用 Cookie，不重复扫码。

## YesPlayMusic 预期挂载点

上游项目常见结构是 Vue 2 + Vue CLI Electron：

- `src/api/track.js`：播放 URL 获取逻辑。把原 `/song/url` 或 `/song/url/v1` 调用替换为 `resolveSongUrl(id, selectedQuality)`。
- `src/components/TrackList.vue` 或歌曲右键菜单组件：增加“下载”动作，调用 `createDownloadTask(id, selectedQuality)`。
- `src/store/player.js` 或播放器 action：如果 URL 解析失败，展示本项目返回的 `message/failure_summary/diagnostics`，不要静默降级。
- `src/background.js`：Electron 模式下启动或探测本项目 Flask 服务；如果未运行，提示用户启动本项目后端。

## 最小 Vue 调用示例

```js
import {
  resolveSongUrl,
  createDownloadTask,
  getDownloadHistory,
} from '@/api/netease-url-client';

export async function playWithNeteaseUrl(songId, quality) {
  const data = await resolveSongUrl(songId, quality);
  if (!data.url) {
    throw new Error(data.failure_summary || '没有可播放链接');
  }
  return data.url;
}

export async function downloadWithNeteaseUrl(songId, quality) {
  const data = await createDownloadTask(songId, quality);
  return data.task;
}

export async function loadNeteaseUrlDownloads() {
  return getDownloadHistory(40);
}
```

## 质量选项映射

YesPlayMusic UI 可直接使用这些 level：

- `standard`
- `exhigh`
- `lossless`
- `hires`
- `sky`
- `jyeffect`
- `jymaster`
- `dolby`
- `vivid`

会员音质无 Cookie 时，本项目会返回明确错误，不应在前端吞掉。

## 下一步需要 YesPlayMusic 仓库

当前环境无法访问 GitHub，`git clone https://github.com/qier222/YesPlayMusic.git` 失败。拿到仓库后执行：

1. 把 `v1_20260627_netease_url_client.js` 复制到 YesPlayMusic 的 `src/api/netease-url-client.js`。
2. 在 `src/api/track.js` 接管播放 URL 解析。
3. 在歌曲菜单/列表增加下载按钮和下载任务状态。
4. 在 Electron `background.js` 启动本项目后端或提示连接状态。
5. 跑 YesPlayMusic 的 `yarn install && yarn electron:serve` 做真实播放和下载验证。
