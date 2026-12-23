# Aria 性能基线 · Phase 1

2026-12-05。**状态：源码级基线已记录，桌面整机基线未建立。** 没有“优化后”数据。目标不是实测结果。架构与阶段建议见 [AUDIT.md](AUDIT.md)。

## 已验证的环境与产物

- Windows x64，内核版本 `10.0.26200`，Intel Core i9-14900KF（32 个逻辑处理器）；源码检查和微基准用 Node `v24.11.1`。项目 `engines` 声明 Node 14/16；本地编译尝试使用 OpenSSL 兼容标志，不视为正式可重建方案。未启动已安装程序、未登录、未连接用户音乐库或读取认证文件。
- 审计工作树：`codex/directory-cleanup` / `f45d02a` + 开始前的本地修改；`package-lock.json` SHA-256 `e41d2047f8f36ddc5ea46e47fe1202e308918739fa757bebfa52298578473770`。
- 原样生产 bundle 尝试（`vue-cli-service electron:build --skipElectronBuild --dest <新临时目录>`）在 webpack `thread-loader` 创建进程时失败 `spawn EPERM`。授权重试未执行：审批服务返回 HTTP 502。没有切换为开发构建或使用旧包冒充当前源码。`wsl.exe -l -q` 在当前权限下返回 `E_ACCESSDENIED`；没有 Linux 桌面证据。
- `dist_electron/win-unpacked` 是既有样本，其打包 Python `main.py` SHA-256 前缀 `2322bd62549b`，当前仓库 Python 源与构建 staging 对应文件均为 `1e43130d68e7`。本地 `Aria.exe` 哈希 `5ccfa045673444ea369bdf362740d51a5d4535133de8e4a5bae88fe606e7532f` 是壳文件标识，**单独不标识被加载的 app/sidecar**；旧包不作为当前发布基线。

### 实际测量：既有包的文件大小

`Get-ChildItem -LiteralPath <目录> -Recurse -File | Measure-Object -Property Length -Sum`；以下仅为文件字节数，不是内存，也不是单路由实际下载量。

| 既有产物 | 字节 |
|---|---:|
| `win-unpacked/resources/app/js`（3 文件） | 1,251,345 |
| `win-unpacked/resources/app/css`（3 文件） | 210,540 |
| `win-unpacked/resources/Netease_url-main/.venv`（1,871 文件） | 42,482,415 |
| `aria_0.4.10_amd64.deb`（仅检查文件大小） | 165,034,044 |

### 实际测量：当前源码歌词定位微基准

从当前 `src/views/lyrics.vue:649–654` 提取原 `findIndex` 回调，在本机 Node 上运行纯数组夹具。每组预热 2,000 次，随后 7 批，每批 10,000 次；数字为**每批平均单次耗时的中位数**，包含回调设置和结果校验，不是单次 p50。错误索引会使基准失败。

| 合成歌词行数 | 定位末行的谓词调用数 | 7 批的中位数（µs/次） | 7 批平均值范围（µs/次） |
|---|---:|---:|---:|
| 300 | 300 | 0.675 | 0.671–0.707 |
| 10,000（压力输入，不是常见歌词） | 10,000 | 22.268 | 22.234–22.386 |

这验证了线性行为，没有测 Electron/Vue 观察、定时唤醒、实际歌词或 DOM 平滑滚动。结果不支持把查找本身排在启动/缓存之前。可从 Electron 源码目录在 PowerShell 重跑：

```powershell
@'
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const source = fs.readFileSync('src/views/lyrics.vue', 'utf8');
const match = source.match(/this\.lyric\.findIndex\((\(l, index\) => \{[\s\S]*?\n        \})\);/);
if (!match) throw new Error('Lyric scan source not found');
const callback = new Function('progress', `return ${match[1]};`);
for (const lines of [300, 10000]) {
  const lyric = Array.from({ length: lines }, (_, i) => ({ time: i * 0.25 }));
  function run(iterations) {
    for (let i = 0; i < iterations; i++) {
      const expected = i * 97 % lines;
      const actual = lyric.findIndex(callback.call({ lyric }, expected / 4 + 0.125));
      if (actual !== expected) throw new Error(`Unexpected index: ${actual}`);
    }
  }
  let visits = 0;
  const last = callback.call({ lyric }, lyric.at(-1).time);
  lyric.findIndex((line, i) => { visits++; return last(line, i); });
  run(2000);
  const means = Array.from({ length: 7 }, () => {
    const start = performance.now();
    run(10000);
    return (performance.now() - start) * 1000 / 10000;
  }).sort((a, b) => a - b);
  console.log({ lines, visits, medianBatchMeanUs: means[3], means });
}
'@ | node
```

### 仓库检查

| 已运行的旧有检查 | 结果 |
|---|---|
| `v7_20260628_progressive_image_loading_check.js` | 通过；源码断言，不是网络或图片内存测量 |
| `v85_20260809_linux_migration_check.js` | 通过；静态断言，不是 Linux 运行验收 |
| `v84_20260713_library_coverflow_runtime_budget_check.js` | 失败，断言旧变量名及 9 槽常量；当前实现在源码确有前后各 5 槽的渲染窗口。不能据此判定 DOM 性能回归或宣布无回归 |
| `v83_20260712_library_progress_drag_check.js` | 失败，现有源码未满足旧自定义拖动结构断言；必须实际以鼠标、触摸、键盘验证。未修改断言，也不先认定为测试过时 |

## 整机补测协议（尚未执行）

1. **锁定身份和环境。** 确认主线后冻结完整源码（含未提交改动按用户许可处理）、lockfile、Python 源/依赖、WebView/OS 版本和可执行产物哈希；保持 staging 文件无旧配置/登录缓存。保留同平台发布版 A 与 B，使用各自隔离的 profile 和独立测试账号，固定 GPU 驱动、硬件加速、显示器/刷新率/DPI、电源策略和网络配置。不启动旧版和新版抢占同一端口，不先清理实际用户数据。报告 Windows 和 Linux 两份数据，绝不横向归并内存。
2. **统计完整归属。** 从进程启动/退出事件跟踪应用根进程、renderer/WebView、GPU、utility、音频进程、Python 和其他应用启动的 helper；运行中 PID 变化也要计入。对重新挂接或复用的系统 WebView/helper 按专用 profile、启动事件及父子关系核对，不误计其他应用，也不只测壳。无法可靠区分时先用专用会话或 VM；异步子进程捕捉必须覆盖短生命周期，缺项标为不完整。
3. **统一指标。** Windows Private Working Set（`WorkingSetPrivate`，不是 private bytes 或总 working set），Linux `/proc/<pid>/smaps_rollup` 的 `Pss`；汇总各时刻进程组，再计算分位数。以累计用户态+内核态 CPU 的差值除以经过时间，100% 为一核；GPU 按平台记录进程归属的渲染/解码引擎活跃率和硬件配置，不把重叠引擎简单相加；功耗如无可靠仪器则注明未测。同步记录缓存磁盘用量、请求数/重复字节、音频 underrun/中断、掉帧、长任务及接口错误。采样默认每秒一次；8 h 留存原始样本与事件时间，最终报告无效样本和原因。
4. **等价、可重放。** 首次可用定义为从启动命令到首个有反馈的可操作主界面（通过自动化点击/输入验证），另记首次绘制、Node/Python ready、首响；不能以 `ready-to-show` 或打开空壳冒充。冷启动在重启后或还原对照环境执行，记录 profile/服务预热差异；建议至少 10 次冷启动给 p50/p95，稳定场景至少 3 次各 5 分钟，注明预热窗口。对比用同一授权 MP3/FLAC/AAC 和 10k 条脱敏歌单，浏览路径、输入和设备一致；平台集成另外用真实桌面和设备跑。功能与性能须分别验收。

| # | 必测场景 | 采集重点 | 本次整机数据 |
|---:|---|---|---|
| 1 | 冷启动 | 空/热/大缓存，首帧、可交互、服务 ready、启动峰值 | 未测 |
| 2 | 登录后空闲 | 内存、CPU、GPU、请求数、后台服务状态 | 未测 |
| 3 | 普通音乐播放 | 首响、音量、缓冲、连续性 | 未测 |
| 4 | 无损音乐播放 | FLAC 首响、seek、重复流量、内存、质量等价 | 未测 |
| 5 | 万首歌单浏览 | 冷载/已加载分页、搜索、滚动帧时间、DOM 峰值、键盘焦点 | 未测 |
| 6 | 连续切歌 | 快速连发的最后曲目状态、请求取消、监听数量、首响 | 未测 |
| 7 | 歌词页面 | 同步与翻译、跳转、滚动帧时间、显示/隐藏对照 | 未测（只有上文微基准） |
| 8 | 最小化后台播放 | 播放不间断、系统媒体控制、CPU/GPU、回到前台 | 未测 |
| 9 | 纯后台播放 | 释放窗口、播放/恢复/托盘；旧版只可测隐藏窗口，不标 headless | 未测 / 原模式不存在 |
| 10 | 连续运行 8 小时 | 内存时间序列和峰值、缓存上限、故障/恢复数量 | 未测 |
| 11 | 网络断开及恢复 | 背压、重试频率、播放链接刷新、恢复时间、错误可见 | 未测 |
| 12 | 音频设备切换 | 热插拔、系统默认/指定设备、休眠恢复、进度和音量 | 未测 |

### 验收口径与放行条件

- 初始目标保持：前台 ≤ 200 MB，纯后台 ≤ 60 MB，后台播放 ≤ 单核 1%，冷启动到可操作 ≤ 1.5 s，正常界面目标 60 FPS（60 Hz 设备约 16.7 ms/帧），万首歌单流畅，8 h 无持续性增长，切换模式不中断音频。预先约定 MB 为 10⁶ 字节；建议报告稳定窗口 p50/p95 与峰值，前述容量/CPU/启动阈值以 p95 校验。8 h 需在已知缓存填充/预热后比较重复场景的稳定窗口和堆/对象的增长，不只比较起点、终点。
- 功能硬门槛：登录、下载及授权限制、音质、歌曲切换/跳转、进度/队列一致、歌词、托盘/媒体键、窗口恢复及数据回滚无回归。前台样式不以禁用动画/GPU、转码或省略后端换取分数。已知的平台降级需明确记录与验收。
- Tauri 放行：同机器、同功能场景、同缓存口径下经多次对照确认优势大于运行波动；建议至少一个关键常驻资源指标在两平台分别改善约 20% 或明确消除预算超标，无不可接受退化。指标及幅度由用户在基线后确认；没有等价数据就保留 Electron。
- 恢复条件：确定审计主线、打通当前源码的 Windows 生产构建和隔离运行授权，再进入桌面基准；Linux 需要真实桌面环境及对应 Wayland/X11 会话。没有这两项就保留缺测，不计算节省，也不启动 Phase 2。

统计依据：Microsoft Win32 的 Working Set / Memory Performance Information，Linux Kernel `/proc` 文档的 `smaps_rollup`/PSS。既有包、合成脚本和静态测试不替代应用整机基准。

## 2026-12-05 源码实施后的证据

生产主进程与 renderer 完成编译；确认初始 HTML 不预取两套播放页。10 项确定性源码行为检查通过。应用初始化与服务日志已增加时间标记，但未从实际安装产物采集冷启动、PSS、Private Working Set、CPU、GPU、缓存占用或播放连续性。旧版没有同设备可比整机基线；目前不计算百分比、节省字节或达标与否。Docker GUI、Windows 原生及 8 小时压力均未运行；详细关卡见 [发布清单](RELEASE_CHECKLIST.md)。

## Phase 4 实测范围（2026-12-05）

没有安装后性能数据。真实 Electron 夹具、包体大小与后端冒烟不能充当整机性能、音频输出或 8 小时稳定性证据。原因和后续补测入口见 [环境记录](ENVIRONMENT_BLOCKERS.md) 与 [性能报告](../release/reports/PERFORMANCE_REPORT.md)。

## Phase 5 安装工件进程组快照

当前 Electron 版预算按 Phase 5：冷启动到可交互 ≤1.5 s、普通前台 ≤200 MB、后台播放 ≤150 MB、后台播放 CPU ≤单核 1%、UI 60 FPS、Balanced 30 FPS、不可见时停止装饰性绘制、8 小时无崩溃；前文 60 MB 是早期独立纯播放目标，不是本次 Electron 版验收阈值。WSLg 实际工件的 `smaps_rollup` 样本包含主进程、Chromium 子进程及独立 Python；实际前台快照超过 200 MB。探针启动用时不是可比较的冷启动统计。详情、口径与原始数据见 [Phase 5 性能报告](../release/phase5/reports/PERFORMANCE_REPORT.md)。无旧版同机基线，不计算改善比例；Windows Private Working Set、后台 CPU、帧时间、应力与 8 小时 NOT RUN。
