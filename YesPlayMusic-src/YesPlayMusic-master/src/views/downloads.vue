<template>
  <div class="downloads-page">
    <div class="downloads-shell">
      <section class="download-hero" aria-label="下载概览">
        <h1>下载历史</h1>

        <div class="summary-grid" aria-label="下载统计">
          <div class="summary-tile">
            <span>进行中</span>
            <strong>{{ summary.downloading || 0 }}</strong>
          </div>
          <div class="summary-tile">
            <span>已完成</span>
            <strong>{{ summary.completed || 0 }}</strong>
          </div>
          <div class="summary-tile">
            <span>失败/受阻</span>
            <strong>{{ summary.failed || 0 }}</strong>
          </div>
        </div>
      </section>

      <section class="history-shell">
        <div class="history-head">
          <div>
            <h2>结果与任务</h2>
          </div>
          <div class="history-tools">
            <button
              v-for="filter in filters"
              :key="filter.value"
              class="filter-pill"
              :class="{ active: activeFilter === filter.value }"
              type="button"
              @click="activeFilter = filter.value"
            >
              {{ filter.label }}
            </button>
            <button class="refresh-button" type="button" @click="refreshAll">
              刷新
            </button>
            <button
              class="refresh-button"
              type="button"
              @click="openDownloadDirectoryFromPage"
            >
              打开目录
            </button>
          </div>
        </div>

        <div v-if="filteredHistory.length > 0" class="history-list">
          <article
            v-for="task in filteredHistory"
            :key="task.task_id || task.id || task.file_path"
            class="history-row"
            :class="statusClass(task)"
          >
            <div class="cover-thumb" :style="coverStyle(task)">
              <img
                v-if="coverUrl(task)"
                :src="coverUrl(task)"
                :alt="`${taskTitle(task)} 封面`"
                loading="lazy"
              />
              <span v-else class="cover-fallback" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <path d="M7 17V7l10-2v10" />
                  <circle cx="7" cy="17" r="3" />
                  <circle cx="17" cy="15" r="3" />
                </svg>
              </span>
            </div>

            <div class="track-cell">
              <div class="track-title">
                <strong>{{ taskTitle(task) }}</strong>
                <span class="quality-badge">{{
                  task.quality_name ||
                  task.quality ||
                  task.requested_quality ||
                  '-'
                }}</span>
              </div>
              <div class="track-meta">{{ taskMeta(task) }}</div>
              <div v-if="taskProblem(task)" class="task-problem">
                {{ taskProblem(task) }}
              </div>
            </div>

            <div class="metric-cell hide-sm">
              <span>时间</span>
              <strong>{{ task.duration_text || '-' }}</strong>
            </div>
            <div class="metric-cell hide-sm">
              <span>比特率</span>
              <strong>{{ task.bitrate_text || '-' }}</strong>
            </div>
            <div class="metric-cell hide-md">
              <span>位深</span>
              <strong>{{ task.bit_depth_text || '-' }}</strong>
            </div>

            <div class="status-cell hide-sm">
              <span>状态</span>
              <strong :class="statusTextClass(task)">
                <i></i>{{ statusText(task) }}
              </strong>
            </div>

            <button
              class="history-action"
              :class="`action-${primaryAction(task).action}`"
              type="button"
              :disabled="
                !primaryAction(task).enabled || taskActionLoading(task)
              "
              :aria-label="primaryAction(task).label"
              :title="primaryAction(task).label"
              @click="controlDownloadTask(task)"
            >
              <svg
                v-if="primaryAction(task).icon === 'pause'"
                viewBox="0 0 24 24"
              >
                <path d="M9 5v14M15 5v14" />
              </svg>
              <svg
                v-else-if="primaryAction(task).icon === 'play'"
                viewBox="0 0 24 24"
              >
                <path d="M8 5v14l11-7z" />
              </svg>
              <svg
                v-else-if="primaryAction(task).icon === 'folder'"
                viewBox="0 0 24 24"
              >
                <path d="M4 6h6l2 2h8v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z" />
              </svg>
              <svg
                v-else-if="primaryAction(task).icon === 'refresh'"
                viewBox="0 0 24 24"
              >
                <path d="M20 12a8 8 0 1 1-2.35-5.65" />
                <path d="M20 4v6h-6" />
              </svg>
              <svg v-else viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="9" />
                <path d="M12 7v5l3 2" />
              </svg>
            </button>

            <div v-if="showProgress(task)" class="progress-line">
              <span :style="{ width: `${progressValue(task)}%` }"></span>
            </div>
          </article>
        </div>

        <div v-else class="empty">
          {{ downloadHistoryError || '暂无下载记录' }}
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import {
  getBackendHealth,
  getDownloadHistory,
  openDownloadDirectory,
  pauseDownloadTask,
  resumeDownloadTask,
  retryDownloadTask,
  showDownloadTaskFile,
} from '@/api/neteaseUrl';
import { mapActions } from 'vuex';
import { resizeImageUrl } from '@/utils/image';

export default {
  name: 'Downloads',
  data() {
    return {
      backendStatus: '核心服务状态未检查',
      downloadHistory: [],
      downloadHistoryError: '',
      downloadLoading: false,
      summary: {
        total: 0,
        downloading: 0,
        completed: 0,
        failed: 0,
      },
      activeFilter: 'all',
      actionLoadingByTask: {},
      refreshTimer: null,
      filters: [
        { value: 'all', label: '全部' },
        { value: 'active', label: '进行中' },
        { value: 'completed', label: '已完成' },
        { value: 'failed', label: '失败' },
      ],
    };
  },
  computed: {
    filteredHistory() {
      if (this.activeFilter === 'all') return this.downloadHistory;
      if (this.activeFilter === 'active') {
        return this.downloadHistory.filter(task =>
          ['queued', 'downloading', 'metadata', 'paused'].includes(
            String(task.status || '').toLowerCase()
          )
        );
      }
      if (this.activeFilter === 'completed') {
        return this.downloadHistory.filter(
          task => String(task.status || '').toLowerCase() === 'completed'
        );
      }
      return this.downloadHistory.filter(task =>
        ['failed', 'blocked', 'downgraded'].includes(
          String(task.status || '').toLowerCase()
        )
      );
    },
  },
  created() {
    this.refreshAll(false);
    this.refreshTimer = window.setInterval(() => {
      this.refreshDownloads(false);
    }, 3000);
  },
  beforeDestroy() {
    if (this.refreshTimer) {
      window.clearInterval(this.refreshTimer);
      this.refreshTimer = null;
    }
  },
  methods: {
    ...mapActions(['showToast']),
    refreshAll(showToast = true) {
      this.refreshBackendStatus(showToast);
      this.refreshDownloads(showToast);
    },
    normalizeHistory(payload) {
      if (Array.isArray(payload)) return payload;
      if (Array.isArray(payload?.items)) return payload.items;
      if (Array.isArray(payload?.history)) return payload.history;
      if (Array.isArray(payload?.tasks)) return payload.tasks;
      if (Array.isArray(payload?.downloads)) return payload.downloads;
      return [];
    },
    normalizeSummary(payload, items) {
      const summary = payload?.summary || {};
      return {
        total: Number(summary.total ?? items.length) || 0,
        downloading:
          Number(summary.downloading) ||
          items.filter(task =>
            ['queued', 'downloading', 'metadata', 'paused'].includes(
              String(task.status || '').toLowerCase()
            )
          ).length,
        completed:
          Number(summary.completed) ||
          items.filter(
            task => String(task.status || '').toLowerCase() === 'completed'
          ).length,
        failed:
          Number(summary.failed) ||
          items.filter(task =>
            ['failed', 'blocked', 'downgraded'].includes(
              String(task.status || '').toLowerCase()
            )
          ).length,
      };
    },
    refreshBackendStatus(showToast = true) {
      getBackendHealth()
        .then(result => {
          this.backendStatus =
            result.ok === false ? '核心服务异常' : '核心服务可用';
          if (showToast) this.showToast(this.backendStatus);
        })
        .catch(error => {
          this.backendStatus = `核心服务不可用：${error?.message || error}`;
          if (showToast) this.showToast(this.backendStatus);
        });
    },
    refreshDownloads(showToast = true) {
      if (this.downloadLoading) return;
      this.downloadLoading = true;
      getDownloadHistory(60)
        .then(result => {
          const items = this.normalizeHistory(result);
          this.downloadHistory = items;
          this.summary = this.normalizeSummary(result, items);
          this.downloadHistoryError = '';
          if (showToast) this.showToast('下载历史已刷新');
        })
        .catch(error => {
          this.downloadHistory = [];
          this.summary = this.normalizeSummary({}, []);
          this.downloadHistoryError = `下载历史获取失败：${
            error?.message || error
          }`;
          if (showToast) this.showToast(this.downloadHistoryError);
        })
        .finally(() => {
          this.downloadLoading = false;
        });
    },
    openDownloadDirectoryFromPage() {
      openDownloadDirectory()
        .then(result => {
          this.showToast(result.message || '已打开下载目录');
        })
        .catch(error => {
          this.showToast(`打开下载目录失败：${error?.message || error}`);
        });
    },
    taskTitle(task) {
      const song = typeof task.song === 'object' ? task.song : {};
      const album = typeof task.album === 'object' ? task.album : {};
      return (
        task.name ||
        task.title ||
        task.music_name ||
        task.song_name ||
        task.songName ||
        task.songTitle ||
        task.task_name ||
        task.filename ||
        song.name ||
        song.title ||
        album.name ||
        task.id ||
        task.task_id ||
        '未知歌曲'
      );
    },
    coverUrl(task) {
      const album = typeof task.album === 'object' ? task.album : {};
      const song = typeof task.song === 'object' ? task.song : {};
      const songAlbum = typeof song.al === 'object' ? song.al : {};
      const metadata = typeof task.metadata === 'object' ? task.metadata : {};
      const url =
        task.cover_url ||
        task.coverUrl ||
        task.coverImgUrl ||
        task.cover_img_url ||
        task.cover_image_url ||
        task.imageUrl ||
        task.image_url ||
        task.pic_url ||
        task.picUrl ||
        task.album_pic ||
        task.albumPic ||
        album.picUrl ||
        album.coverImgUrl ||
        song.picUrl ||
        song.coverImgUrl ||
        songAlbum.picUrl ||
        songAlbum.coverImgUrl ||
        metadata.picUrl ||
        metadata.coverImgUrl ||
        metadata.cover_url ||
        metadata.coverUrl ||
        '';
      return resizeImageUrl(url, 96);
    },
    coverStyle(task) {
      if (this.coverUrl(task)) return {};
      const source = String(
        this.taskTitle(task) || task.task_id || task.id || task.music_id || ''
      );
      let hash = 0;
      for (let index = 0; index < source.length; index += 1) {
        hash = (hash * 31 + source.charCodeAt(index)) % 360;
      }
      return {
        '--cover-from': `hsl(${hash}, 36%, 32%)`,
        '--cover-to': `hsl(${(hash + 42) % 360}, 24%, 12%)`,
      };
    },
    taskMeta(task) {
      const status = String(task.status || '').toLowerCase();
      if (task.file_path) return task.filename || task.file_path;
      if (status === 'paused') return '已暂停：点击继续后恢复下载。';
      if (status === 'queued') return '排队中：等待下载线程接手。';
      if (status === 'metadata')
        return '写入元信息：正在写入封面、歌词和音频标签。';
      return (
        task.artist ||
        task.artists ||
        task.album ||
        '等待后端返回保存路径与元数据。'
      );
    },
    taskProblem(task) {
      return (
        task.quality_warning ||
        task.error ||
        task.failure_summary ||
        task.url_failure_summary ||
        ''
      );
    },
    primaryAction(task) {
      if (task.primary_action) return task.primary_action;
      const status = String(task.status || '').toLowerCase();
      if (status === 'downloading') {
        return {
          action: 'pause',
          label: '暂停下载',
          icon: 'pause',
          enabled: true,
        };
      }
      if (status === 'paused') {
        return {
          action: 'resume',
          label: '继续下载',
          icon: 'play',
          enabled: true,
        };
      }
      if (status === 'completed') {
        return {
          action: 'show',
          label: '打开文件夹',
          icon: 'folder',
          enabled: Boolean(task.file_path),
        };
      }
      if (['failed', 'blocked', 'downgraded'].includes(status)) {
        return {
          action: 'retry',
          label: '重新下载',
          icon: 'refresh',
          enabled: Boolean(task.music_id),
        };
      }
      if (status === 'metadata') {
        return {
          action: 'wait',
          label: '写入中',
          icon: 'clock',
          enabled: false,
        };
      }
      if (status === 'queued') {
        return {
          action: 'wait',
          label: '等待中',
          icon: 'clock',
          enabled: false,
        };
      }
      return { action: 'none', label: '无操作', icon: 'clock', enabled: false };
    },
    statusText(task) {
      const status = String(task.status || '').toLowerCase();
      const progress = this.progressValue(task);
      const map = {
        queued: '等待中',
        downloading: `下载中 ${progress}%${
          task.speed_text && task.speed_text !== '-'
            ? ` / ${task.speed_text}`
            : ''
        }`,
        paused: `已暂停 ${progress}%`,
        metadata: '写入元信息',
        completed: `已完成${
          task.saved_size_formatted ? ` / ${task.saved_size_formatted}` : ''
        }`,
        failed: '失败',
        blocked: '受阻',
        downgraded: '降级',
      };
      return map[status] || status || '未知';
    },
    statusClass(task) {
      const status = String(task.status || '').toLowerCase();
      return {
        'is-active': ['queued', 'downloading', 'metadata'].includes(status),
        'is-paused': status === 'paused',
        'is-completed': status === 'completed',
        'is-failed': ['failed', 'blocked', 'downgraded'].includes(status),
      };
    },
    statusTextClass(task) {
      const status = String(task.status || '').toLowerCase();
      return {
        status: true,
        active: ['queued', 'downloading', 'metadata'].includes(status),
        warn: status === 'paused' || status === 'downgraded',
        ok: status === 'completed',
        bad: status === 'failed' || status === 'blocked',
      };
    },
    progressValue(task) {
      const value = Number(task.progress || 0);
      if (!Number.isFinite(value)) return 0;
      return Math.max(0, Math.min(100, Math.round(value)));
    },
    showProgress(task) {
      const status = String(task.status || '').toLowerCase();
      return (
        ['queued', 'downloading', 'paused', 'metadata'].includes(status) ||
        this.progressValue(task) > 0
      );
    },
    taskActionLoading(task) {
      return Boolean(this.actionLoadingByTask[task.task_id || task.id]);
    },
    setTaskActionLoading(task, loading) {
      const taskId = task.task_id || task.id;
      this.$set(this.actionLoadingByTask, taskId, loading);
    },
    controlDownloadTask(task) {
      const taskId = task.task_id || task.id;
      const action = this.primaryAction(task);
      if (!taskId || !action.enabled) return;
      const actions = {
        show: showDownloadTaskFile,
        retry: retryDownloadTask,
        pause: pauseDownloadTask,
        resume: resumeDownloadTask,
      };
      const run = actions[action.action];
      if (!run) {
        this.showToast(`未知下载操作：${action.action}`);
        return;
      }
      this.setTaskActionLoading(task, true);
      run(taskId)
        .then(result => {
          this.showToast(result.message || action.label || '下载任务已更新');
          this.refreshDownloads(false);
        })
        .catch(error => {
          this.showToast(`下载任务操作失败：${error?.message || error}`);
        })
        .finally(() => {
          this.setTaskActionLoading(task, false);
        });
    },
  },
};
</script>

<style lang="scss" scoped>
.downloads-page {
  width: 100%;
  max-width: 100%;
  min-height: auto;
  margin-top: 24px;
  padding: 0 0 72px;
  overflow-x: hidden;
  color: var(--color-text);
  background: transparent;
  box-sizing: border-box;
}

.downloads-page * {
  box-sizing: border-box;
}

.downloads-shell {
  width: min(1180px, 100%);
  max-width: 100%;
  margin: 0 auto;
  padding: 4px 0 0;
}

.download-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, max-content);
  gap: clamp(28px, 4vw, 56px);
  align-items: end;
  max-width: 100%;
  margin-bottom: 24px;
  padding: 2px 0 0;

  h1 {
    max-width: 720px;
    margin: 0;
    color: var(--color-text);
    font-size: 36px;
    font-weight: 760;
    letter-spacing: -0.025em;
    line-height: 1.1;
    text-wrap: balance;
  }
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(96px, 124px));
  gap: 10px;
  align-self: end;
  justify-self: end;
  max-width: 100%;
}

.summary-tile {
  min-height: 92px;
  padding: 14px 16px;
  border: 1px solid var(--color-border-hairline);
  border-radius: var(--radius-md, 12px);
  background: var(--color-surface);
  box-shadow: var(--shadow-xs);

  span {
    display: block;
    color: var(--color-secondary);
    font-size: 12px;
    font-weight: 600;
  }

  strong {
    display: block;
    margin-top: 12px;
    color: var(--color-text);
    font-size: 24px;
    font-weight: 760;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
}

.history-shell {
  max-width: 100%;
  min-height: 300px;
  overflow: hidden;
  border-radius: var(--radius-lg, 16px);
  background: var(--color-surface);
  border: 1px solid var(--color-border-hairline);
  box-shadow: var(--shadow-xs);
  padding: 0 22px;
}

.history-head {
  min-height: 68px;
  display: grid;
  grid-template-columns: minmax(120px, 1fr) minmax(0, auto);
  gap: 16px;
  align-items: center;
  padding: 16px 0;
  border-bottom: 1px solid var(--color-border-hairline);

  h2 {
    margin: 0;
    color: var(--color-text);
    font-size: 18px;
    font-weight: 700;
    line-height: 1.2;
  }
}

.history-tools {
  display: flex;
  min-width: 0;
  max-width: 100%;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.filter-pill,
.refresh-button {
  height: 34px;
  border: 1px solid var(--color-border-hairline);
  border-radius: 999px;
  padding: 0 14px;
  color: var(--color-secondary);
  background: var(--color-surface-subtle);
  font-size: 13px;
  font-weight: 600;
  transition: color var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease,
    border-color var(--motion-dur-hover, 130ms) ease;
  white-space: nowrap;

  &:hover {
    color: var(--color-text);
    background: var(--color-surface-hover);
  }
}

.filter-pill.active {
  color: #ffffff;
  background: var(--color-primary);
  border-color: var(--color-primary);
}

.history-list {
  max-width: 100%;
  overflow: hidden;
}

.history-row {
  position: relative;
  min-height: 78px;
  display: grid;
  grid-template-columns:
    48px minmax(180px, 1fr) minmax(64px, 0.38fr) minmax(76px, 0.42fr)
    minmax(60px, 0.34fr) minmax(112px, 0.72fr)
    42px;
  gap: clamp(10px, 1.15vw, 14px);
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--color-border-hairline);

  &:last-child {
    border-bottom: 0;
  }
}

.cover-thumb {
  width: 48px;
  height: 48px;
  position: relative;
  overflow: hidden;
  border-radius: var(--radius-sm, 8px);
  background: var(--color-surface-subtle);
  border: 1px solid var(--color-border-hairline);

  img {
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
  }
}

.cover-fallback {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--color-secondary);
  z-index: 1;

  svg {
    width: 20px;
    height: 20px;
  }
}

svg {
  stroke: currentColor;
  fill: none;
  stroke-width: 1.85;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.track-cell {
  min-width: 0;
}

.track-title {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;

  strong {
    min-width: 0;
    overflow: hidden;
    color: var(--color-text);
    font-size: 14px;
    font-weight: 620;
    line-height: 1.25;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.quality-badge {
  flex: 0 0 auto;
  height: 20px;
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0 8px;
  color: var(--color-secondary);
  background: var(--color-surface-subtle);
  font-size: 10px;
  font-weight: 700;
}

.track-meta,
.task-problem {
  margin-top: 4px;
  overflow: hidden;
  color: var(--color-secondary);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-problem {
  color: var(--color-warning, #D9822B);
}

.metric-cell,
.status-cell {
  min-width: 0;

  span {
    display: block;
    margin-bottom: 4px;
    color: var(--color-text-muted, var(--color-secondary));
    font-size: 11px;
    font-weight: 600;
  }

  strong {
    color: var(--color-text);
    font-size: 12px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
}

.status {
  display: inline-flex;
  align-items: center;
  gap: 6px;

  i {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: currentColor;
  }
}

.status.ok {
  color: var(--color-success, #24A16B);
}

.status.warn {
  color: var(--color-warning, #D9822B);
}

.status.bad {
  color: var(--color-danger, #E04856);
}

.status.active {
  color: var(--color-primary, #E94E62);
}

.history-action {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 999px;
  padding: 0;
  color: var(--color-secondary);
  background: transparent;
  transition: transform var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease;

  svg {
    width: 17px;
    height: 17px;
  }

  &:hover:not(:disabled) {
    color: var(--color-text);
    background: var(--color-surface-subtle);
  }

  &:disabled {
    opacity: 0.35;
    background: transparent;
    cursor: default;
  }
}

.progress-line {
  grid-column: 2 / 7;
  height: 4px;
  align-self: end;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-surface-subtle);

  span {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--color-primary);
    transition: width 240ms ease;
  }
}

.empty {
  min-height: 200px;
  display: grid;
  place-items: center;
  padding: 34px 24px 58px;
  color: var(--color-secondary);
  font-size: 14px;
  text-align: center;
}

@media (max-width: 1080px) {
  .download-hero {
    grid-template-columns: 1fr;
  }

  .summary-grid {
    width: 100%;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    justify-self: stretch;
  }

  .history-row {
    grid-template-columns: 48px minmax(160px, 1fr) 78px 78px 104px 42px;
  }

  .hide-md {
    display: none;
  }

  .progress-line {
    grid-column: 2 / 6;
  }
}

@media (max-width: 760px) {
  .history-head {
    grid-template-columns: 1fr;
  }

  .history-tools {
    justify-content: flex-start;
  }

  .history-row {
    min-height: 72px;
    grid-template-columns: 44px minmax(0, 1fr) 36px;
    gap: 12px;
  }

  .hide-sm {
    display: none;
  }

  .cover-thumb {
    width: 44px;
    height: 44px;
  }

  .progress-line {
    grid-column: 2 / 3;
  }
}
</style>
