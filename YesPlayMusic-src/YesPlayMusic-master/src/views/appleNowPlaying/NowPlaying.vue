<template>
  <section
    id="apple-now-playing-page"
    ref="page"
    :class="{
      'is-active': visible,
      'is-playing': state.playing && visible,
      'is-reduced': reduced,
    }"
    aria-label="正在播放"
  >
    <canvas
      v-show="fluidEnabled"
      ref="fluid"
      class="anp-fluid"
      aria-hidden="true"
    ></canvas>
    <div
      v-if="background === 'cover' && coverUrl && !coverFailed"
      class="anp-cover-background"
      :style="{ backgroundImage: 'url(' + JSON.stringify(coverUrl) + ')' }"
      aria-hidden="true"
    ></div>

    <header class="anp-toolbar">
      <button
        type="button"
        class="anp-tool-pill"
        aria-label="收起播放页"
        title="收起播放页"
        @click="$store.commit('toggleLyrics')"
      >
        <svg-icon icon-class="arrow-down" />
      </button>
      <span class="anp-spacer"></span>
      <button
        v-if="canFullscreen"
        type="button"
        :aria-label="fullscreen ? '退出全屏' : '全屏'"
        :title="fullscreen ? '退出全屏' : '全屏'"
        @click="toggleFullscreen"
      >
        <svg-icon :icon-class="fullscreen ? 'fullscreen-exit' : 'fullscreen'" />
      </button>
      <button
        type="button"
        aria-label="播放页设置"
        title="播放页设置"
        :aria-expanded="panel === 'settings'"
        :aria-pressed="panel === 'settings' ? 'true' : 'false'"
        @click="setPanel('settings')"
      >
        <svg-icon icon-class="settings" />
      </button>
      <button
        v-if="state.canEditQueue"
        type="button"
        aria-label="播放队列"
        title="播放队列"
        :aria-expanded="panel === 'queue'"
        :aria-pressed="panel === 'queue' ? 'true' : 'false'"
        @click="setPanel('queue')"
      >
        <svg-icon icon-class="list" />
      </button>
    </header>

    <div class="anp-layout">
      <!-- Left Region: Cover Crossfade + Track Info -->
      <div class="anp-main">
        <div class="apple-now-playing-cover-slot">
          <div class="apple-now-playing-cover">
            <svg-icon icon-class="play" aria-hidden="true" />
            <img
              v-if="outgoingCoverUrl"
              ref="outgoingCover"
              class="anp-cover-layer anp-cover-outgoing"
              :src="outgoingCoverUrl"
              alt=""
              aria-hidden="true"
              decoding="async"
            />
            <img
              v-if="coverUrl && !coverFailed"
              :key="coverUrl + coverAnonymous"
              ref="cover"
              class="anp-cover-layer anp-cover-active"
              :crossorigin="coverAnonymous ? 'anonymous' : null"
              :src="coverUrl"
              alt=""
              decoding="async"
              @load="coverLoaded"
              @error="coverError"
            />
          </div>
        </div>

        <div ref="trackMeta" class="apple-now-playing-meta">
          <div class="apple-now-playing-track">
            <div class="apple-now-playing-title" :title="state.title">
              {{ state.title || '未在播放' }}
            </div>
            <div class="anp-artist" :title="artistAndAlbum">
              {{ artistAndAlbum }}
            </div>
          </div>
          <div class="anp-meta-actions">
            <button
              v-if="state.albumId"
              type="button"
              aria-label="转到专辑"
              title="转到专辑"
              @click="goToAlbum"
            >
              <svg-icon icon-class="arrow-right" />
            </button>
            <button
              type="button"
              :disabled="!state.trackId"
              aria-label="收藏"
              title="收藏"
              :aria-pressed="!!state.liked"
              @click="adapter.like()"
            >
              <svg-icon :icon-class="state.liked ? 'heart-solid' : 'heart'" />
            </button>
          </div>
        </div>
      </div>

      <!-- Right Region: Settings / Queue / Lyrics -->
      <aside
        v-if="panel === 'settings'"
        class="anp-panel anp-settings"
        aria-label="播放页设置"
      >
        <h2>播放页设置</h2>
        <label>
          视觉性能
          <select v-model="mode">
            <option value="eco">节能</option>
            <option value="balanced">均衡</option>
            <option value="high">高画质</option>
          </select>
        </label>
        <label>
          背景
          <select v-model="background">
            <option value="fluid">流体</option>
            <option value="static">静态流体</option>
            <option value="cover">模糊封面</option>
            <option value="solid">纯色</option>
          </select>
        </label>
        <label>
          歌词偏移（毫秒）
          <input
            type="number"
            min="-5000"
            max="5000"
            step="50"
            :value="offset"
            @change="setOffset(Number($event.target.value))"
          />
        </label>
        <label>
          <input v-model="showTranslation" type="checkbox" /> 翻译歌词
        </label>
        <label>
          <input v-model="showRoman" type="checkbox" /> 罗马音
        </label>
      </aside>

      <aside
        v-else-if="panel === 'queue'"
        class="anp-panel anp-queue"
        aria-label="播放队列"
      >
        <h2>播放队列</h2>
        <p v-if="!queueTotal" class="anp-status">队列为空</p>
        <ol v-else :start="queuePage * pageSize + 1">
          <li
            v-for="item in queueItems"
            :key="item.kind + item.index"
            :class="{
              current: item.kind === 'list' && item.index === queue.currentIndex,
            }"
          >
            <button
              type="button"
              class="anp-queue-track"
              :title="queueNames[item.id]"
              @click="jumpTo(item)"
            >
              {{ queueNames[item.id] || '曲目 ' + item.id }}
            </button>
            <template v-if="item.kind === 'next'">
              <button
                type="button"
                aria-label="上移"
                :disabled="item.index === 0"
                @click="moveItem(item, -1)"
              >
                ↑
              </button>
              <button
                type="button"
                aria-label="下移"
                :disabled="item.index === queue.next.length - 1"
                @click="moveItem(item, 1)"
              >
                ↓
              </button>
              <button
                type="button"
                aria-label="移出待播队列"
                @click="adapter.removeQueuedTrack(item.index, item.id)"
              >
                ×
              </button>
            </template>
          </li>
        </ol>
        <div v-if="queueTotal > pageSize" class="anp-queue-pages">
          <button
            type="button"
            :disabled="queuePage === 0"
            @click="queuePage--"
          >
            上一页
          </button>
          <span>{{ queuePage + 1 }} / {{ Math.ceil(queueTotal / pageSize) }}</span>
          <button
            type="button"
            :disabled="(queuePage + 1) * pageSize >= queueTotal"
            @click="queuePage++"
          >
            下一页
          </button>
        </div>
      </aside>

      <div v-else class="anp-lyrics-stage">
        <aside
          ref="lyrics"
          class="anp-panel anp-lyrics"
          aria-label="歌词"
          :class="{ 'anp-lyrics-empty': !lines.length }"
          @wheel.passive="holdFollow"
          @touchstart.passive="holdFollow"
          @pointerdown="holdFollow"
        >
          <p v-if="!lines.length" class="anp-status">{{ lyricStatus }}</p>
          <button
            v-for="(line, index) in lines"
            :key="`${state.trackId}-${line.time}-${index}`"
            :data-line="index"
            type="button"
            class="anp-line"
            :class="{
              current: index === currentLine,
              backing: line.backing,
              near: Math.abs(index - currentLine) === 1,
              passed: currentLine >= 0 && index < currentLine,
            }"
            :aria-current="index === currentLine ? 'true' : null"
            @click="seekLyric(line.time)"
          >
            <span v-if="line.words.length" class="anp-original">
              <span
                v-for="(word, wordIndex) in line.words"
                :key="wordIndex"
                class="anp-word"
              >{{ word.text }}</span>
            </span>
            <span v-else class="anp-original">{{ line.content }}</span>
            <small v-if="showTranslation && line.translation" class="anp-translation">
              {{ line.translation }}
            </small>
            <small v-if="showRoman && line.roman" class="anp-roman">
              {{ line.roman }}
            </small>
          </button>
        </aside>
        <button
          v-if="followPaused && lines.length"
          type="button"
          class="anp-follow-resume"
          @click="resumeFollow"
        >
          恢复歌词同步
        </button>
      </div>
    </div>

    <!-- Bottom Unified Dock: Progress + Controls + Volume + Modes + Queue Entry -->
    <footer class="anp-dock" aria-label="播放控制栏">
      <div class="anp-progress-wrap">
        <span class="anp-time">{{ timeLabel(preview == null ? position : preview) }}</span>
        <input
          type="range"
          aria-label="播放进度"
          :aria-valuetext="timeLabel(preview == null ? position : preview)"
          :disabled="!state.durationMs"
          min="0"
          :max="state.durationMs || 1"
          step="100"
          :value="preview == null ? position : preview"
          @input="onPreviewInput(Number($event.target.value))"
          @change="seek(Number($event.target.value))"
          @blur="preview = null"
        />
        <span class="anp-time">{{ timeLabel(state.durationMs) }}</span>
      </div>

      <div class="anp-dock-controls">
        <div class="anp-dock-left">
          <button
            v-if="state.canEditQueue"
            type="button"
            class="anp-dock-chip"
            :aria-pressed="panel === 'queue' ? 'true' : 'false'"
            @click="setPanel('queue')"
          >
            <svg-icon icon-class="list" />
            <span>队列</span>
          </button>
        </div>

        <div class="anp-transport">
          <button
            type="button"
            aria-label="随机播放"
            title="随机播放"
            :disabled="!state.canEditQueue"
            :aria-pressed="!!state.shuffle"
            @click="adapter.toggleShuffle()"
          >
            <svg-icon icon-class="shuffle" />
          </button>
          <button
            type="button"
            aria-label="上一首"
            title="上一首"
            :disabled="!state.canEditQueue"
            @click="adapter.previous()"
          >
            <svg-icon icon-class="previous" />
          </button>
          <button
            type="button"
            class="anp-play"
            :aria-label="state.playing ? '暂停' : '播放'"
            :title="state.playing ? '暂停' : '播放'"
            @click="adapter.togglePlayback()"
          >
            <svg-icon :icon-class="state.playing ? 'pause' : 'play'" />
          </button>
          <button
            type="button"
            aria-label="下一首"
            title="下一首"
            @click="adapter.next()"
          >
            <svg-icon icon-class="next" />
          </button>
          <button
            type="button"
            :disabled="!state.canEditQueue"
            :aria-label="repeatLabel"
            :title="repeatLabel"
            :aria-pressed="state.repeatMode !== 'off'"
            @click="adapter.toggleRepeat()"
          >
            <svg-icon :icon-class="state.repeatMode === 'one' ? 'repeat-1' : 'repeat'" />
          </button>
        </div>

        <label class="anp-volume">
          <svg-icon icon-class="volume" aria-hidden="true" />
          <input
            type="range"
            aria-label="音量"
            min="0"
            max="1"
            step="0.01"
            :value="state.volume"
            @input="adapter.setVolume(Number($event.target.value))"
          />
        </label>
      </div>
    </footer>
  </section>
</template>

<script>
import { createPlaybackAdapter } from '@/utils/playbackAdapter';
import { createMotionController, MOTION_TOKENS } from '@/utils/motionController';
import { getCloudLyric, getLyric, getTrackDetail, getWordLyric } from '@/api/track';
import { AppleNowPlayingFluidBackground } from './fluidBackground';
import { parseNativeLyrics, lineAt } from './nativeLyrics';
import './upstream-layout.css';

const blank = { trackId: '', durationMs: 0, repeatMode: 'off', volume: 1 };
const modes = {
  eco: { edge: 288, fps: 0 },
  balanced: { edge: 448, fps: 30 },
  high: { edge: 640, fps: 60 },
};
const preferences = new Set(['fluid', 'static', 'cover', 'solid']);
const settingsKey = 'aria-now-playing';
function readSettings() {
  try {
    return JSON.parse(localStorage.getItem(settingsKey)) || {};
  } catch {
    return {};
  }
}
const clamp = (number, min, max) => Math.min(max, Math.max(min, number));

export default {
  name: 'AppleNowPlaying',
  data() {
    const settings = readSettings();
    return {
      state: blank,
      lines: [],
      currentLine: -1,
      lyricStatus: '',
      position: 0,
      preview: null,
      panel: 'lyrics',
      visible: !document.hidden,
      reduced: false,
      fullscreen: false,
      canFullscreen: false,
      mode: Object.prototype.hasOwnProperty.call(modes, settings.mode) ? settings.mode : 'balanced',
      background: preferences.has(settings.background) ? settings.background : 'fluid',
      offset: Number.isFinite(settings.offset) ? clamp(settings.offset, -5000, 5000) : 0,
      showTranslation: settings.showTranslation !== false,
      showRoman: settings.showRoman !== false,
      coverAnonymous: true,
      coverFailed: false,
      outgoingCoverUrl: '',
      followPaused: false,
      queue: { next: [], list: [], currentIndex: -1 },
      queueNames: {},
      queuePage: 0,
      pageSize: 20,
      followTimer: null,
    };
  },
  computed: {
    artistAndAlbum() {
      return [this.state.artist, this.state.album].filter(Boolean).join(' · ');
    },
    coverUrl() {
      return /^https?:\/\//i.test(this.state.artworkUrl || '')
        ? this.$options.filters.resizeImage(this.state.artworkUrl, 640)
        : '';
    },
    fluidEnabled() {
      return ['fluid', 'static'].includes(this.background);
    },
    fluidFps() {
      return this.fluidEnabled && this.background === 'fluid' && !this.reduced
        ? modes[this.mode].fps
        : 0;
    },
    repeatLabel() {
      return { on: '列表循环', one: '单曲循环', off: '顺序播放' }[this.state.repeatMode] || '播放模式';
    },
    queueTotal() {
      return this.queue.next.length + this.queue.list.length;
    },
    queueItems() {
      return Array.from(
        {
          length: Math.max(0, Math.min(this.pageSize, this.queueTotal - this.queuePage * this.pageSize)),
        },
        (_, row) => {
          const index = row + this.queuePage * this.pageSize;
          const priority = index < this.queue.next.length;
          return {
            kind: priority ? 'next' : 'list',
            index: priority ? index : index - this.queue.next.length,
            id: priority ? this.queue.next[index] : this.queue.list[index - this.queue.next.length],
          };
        }
      );
    },
  },
  watch: {
    coverUrl(next, prev) {
      if (prev && prev !== next && !this.coverFailed) {
        this.outgoingCoverUrl = prev;
        this.$nextTick(() => {
          const gen = this.motionController.nextGeneration('coverOut');
          this.motionController.animate(
            'coverOut',
            this.$refs.outgoingCover,
            [{ opacity: 1 }, { opacity: 0 }],
            {
              duration: MOTION_TOKENS.durations.cover,
              easing: MOTION_TOKENS.easing.exit,
              onFinish: ({ interrupted }) => {
                if (!interrupted && this.motionController.isCurrentGeneration('coverOut', gen)) {
                  this.outgoingCoverUrl = '';
                }
              },
            }
          );
        });
      } else if (!next) {
        this.outgoingCoverUrl = '';
      }
      this.coverAnonymous = true;
      this.coverFailed = false;
      this.updateCover(null);
    },
    mode() {
      this.saveOptions();
      this.refreshFrame();
    },
    background() {
      this.saveOptions();
      if (this.fluidEnabled) this.updateCover(this.$refs.cover);
      else {
        this.fluid.stop();
        this.refreshFrame();
      }
    },
    offset() {
      this.saveOptions();
      this.syncClock(performance.now(), true);
    },
    showTranslation: 'saveOptions',
    showRoman: 'saveOptions',
    queueItems: 'loadQueueNames',
    queueTotal(total) {
      this.queuePage = clamp(this.queuePage, 0, Math.max(0, Math.ceil(total / this.pageSize) - 1));
    },
  },
  mounted() {
    this.adapter = createPlaybackAdapter(this.$store);
    this.motionController = createMotionController();
    this.fluid = new AppleNowPlayingFluidBackground(this.$refs.fluid);
    this.frame = 0;
    this.followAfter = 0;
    this.lastPositionFrame = -Infinity;
    this.metrics = { width: 0, height: 0 };
    this.motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    this.motion.addEventListener('change', this.motionChanged);
    this.reduced = this.motion.matches;
    this.motionController.setReduced(this.reduced);
    document.addEventListener('visibilitychange', this.onVisibility);
    document.addEventListener('fullscreenchange', this.onFullscreen);
    window.addEventListener('keydown', this.onKeydown);
    this.canFullscreen = Boolean(document.fullscreenEnabled && this.$root.$el.requestFullscreen);
    this.resizeObserver = new ResizeObserver(this.resize);
    this.resizeObserver.observe(this.$refs.page);
    this.unsubscribe = this.adapter.subscribe(this.onPlayback);
  },
  beforeDestroy() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    window.clearTimeout(this.followTimer);
    this.followTimer = null;
    this.lyricRequest = null;
    if (this.unsubscribe) this.unsubscribe();
    if (this.unwatchQueue) this.unwatchQueue();
    this.resizeObserver.disconnect();
    this.motion.removeEventListener('change', this.motionChanged);
    document.removeEventListener('visibilitychange', this.onVisibility);
    document.removeEventListener('fullscreenchange', this.onFullscreen);
    window.removeEventListener('keydown', this.onKeydown);
    if (document.fullscreenElement === this.$root.$el) {
      document.exitFullscreen().catch(() => {});
    }
    this.motionController.dispose();
    this.fluid.stop();
  },
  methods: {
    onKeydown(event) {
      if (event.key === 'Escape' && !this.fullscreen && !event.defaultPrevented) {
        this.$store.commit('toggleLyrics');
      }
    },
    async toggleFullscreen() {
      try {
        if (document.fullscreenElement === this.$root.$el) await document.exitFullscreen();
        else if (!document.fullscreenElement) await this.$root.$el.requestFullscreen();
      } catch {
        this.$store.dispatch('showToast', '当前窗口无法进入全屏');
      }
    },
    onFullscreen() {
      this.fullscreen = document.fullscreenElement === this.$root.$el;
    },
    goToAlbum() {
      const album = this.state.albumId;
      if (!album) return;
      this.$store.commit('toggleLyrics');
      this.$router.push(`/album/${album}`).catch(error => {
        if (error.name !== 'NavigationDuplicated') {
          this.$store.dispatch('showToast', '无法打开专辑');
        }
      });
    },
    resize(entries) {
      const { width, height } = entries[0].contentRect;
      this.metrics = { width, height };
      this.refreshFrame();
      this.$nextTick(() => {
        if (this.panel === 'lyrics' && !this.followPaused) {
          this.followLine(true);
        }
      });
    },
    motionChanged(event) {
      this.reduced = event.matches;
      this.motionController?.setReduced(this.reduced);
      this.refreshFrame();
    },
    onVisibility() {
      this.visible = !document.hidden;
      cancelAnimationFrame(this.frame);
      this.frame = 0;
      this.fluid.invalidate();
      if (!this.visible) {
        this.motionController?.interruptScroll();
        return;
      }
      this.syncClock(performance.now(), true);
      this.drawFrame(performance.now());
    },
    saveOptions() {
      const { mode, background, offset, showTranslation, showRoman } = this;
      localStorage.setItem(
        settingsKey,
        JSON.stringify({ mode, background, offset, showTranslation, showRoman })
      );
    },
    setOffset(number) {
      if (Number.isFinite(number)) this.offset = clamp(number, -5000, 5000);
    },
    animateTrackTransition() {
      if (!this.visible || this.reduced) return;
      this.$nextTick(() => {
        if (this.$refs.trackMeta) {
          this.motionController.animate(
            'trackMeta',
            this.$refs.trackMeta,
            [
              { opacity: 0.35, transform: 'translate3d(0, 8px, 0)' },
              { opacity: 1, transform: 'translate3d(0, 0, 0)' },
            ],
            {
              duration: MOTION_TOKENS.durations.lyricLine,
              easing: MOTION_TOKENS.easing.enter,
            }
          );
        }
        if (this.$refs.cover) {
          this.motionController.animate(
            'coverIn',
            this.$refs.cover,
            [
              { opacity: 0.25, transform: 'scale(0.96)' },
              { opacity: 1, transform: 'scale(1)' },
            ],
            {
              duration: MOTION_TOKENS.durations.cover,
              easing: MOTION_TOKENS.easing.enter,
            }
          );
        }
      });
    },
    onPlayback(state, previous) {
      this.state = state;
      const trackChanged =
        !previous ||
        previous.trackId !== state.trackId ||
        previous.generation !== state.generation;
      if (trackChanged) {
        this.preview = null;
        this.followAfter = 0;
        this.followPaused = false;
        window.clearTimeout(this.followTimer);
        this.followTimer = null;
        this.motionController.interruptScroll();
        if (previous) {
          this.animateTrackTransition();
        }
        if (
          !previous ||
          previous.trackId !== state.trackId ||
          this.lyricStatus === '正在加载歌词…'
        ) {
          this.loadLyrics(state.trackId);
        }
      }
      if (!state.canEditQueue && this.panel === 'queue') this.setPanel('queue');
      if (this.visible) {
        this.syncClock(performance.now(), true);
        this.scheduleFrame();
      }
    },
    async loadLyrics(trackId) {
      const request = {};
      this.lyricRequest = request;
      this.lines = [];
      this.currentLine = -1;
      this.wordNodes = null;
      this.lyricStatus = trackId ? '正在加载歌词…' : '暂无歌词';
      if (!trackId) return;
      try {
        const track = this.$store.state.player.currentTrack;
        const userId = this.$store.state.data.user?.userId;
        const hasCloudLyric = track.pc !== null && track.cd === null && userId;
        let payload;
        if (hasCloudLyric) {
          const cloud = await getCloudLyric(trackId, userId);
          payload = { lrc: { lyric: cloud?.lrc || '' } };
        } else {
          payload = await getWordLyric(trackId).catch(() => undefined);
          if (this.lyricRequest !== request) return;
          if (!payload?.lrc?.lyric && !payload?.yrc?.lyric) payload = await getLyric(trackId);
        }
        if (this.lyricRequest !== request) return;
        if (!payload) throw new Error('Lyrics unavailable');
        this.lines = Object.freeze(parseNativeLyrics(payload).filter(line => line.content));
        this.lyricStatus = '暂无歌词';
        // Word spans do not exist until Vue patches the new lyric rows. In Eco mode
        // a paused track has no animation frame to correct a premature lookup.
        await this.$nextTick();
        if (this.lyricRequest !== request) return;
        this.wordNodes = null;
        this.syncClock(performance.now(), true);
        this.scheduleFrame();
      } catch {
        if (this.lyricRequest === request) this.lyricStatus = '歌词加载失败';
      }
    },
    updateCover(image) {
      if (this.fluidEnabled) {
        this.fluid.setCover(image && image.complete && image.naturalWidth ? image : null);
      }
      this.refreshFrame();
    },
    coverLoaded(event) {
      if (event.target === this.$refs.cover) {
        this.updateCover(event.target);
        if (!this.reduced && this.$refs.cover) {
          this.motionController.animate(
            'coverIn',
            this.$refs.cover,
            [{ opacity: 0.45 }, { opacity: 1 }],
            {
              duration: MOTION_TOKENS.durations.cover,
              easing: MOTION_TOKENS.easing.enter,
            }
          );
        }
      }
    },
    coverError(event) {
      if (event.target !== this.$refs.cover) return;
      if (this.coverAnonymous) this.coverAnonymous = false;
      else this.coverFailed = true;
      this.updateCover(null);
    },
    refreshFrame() {
      this.fluid.invalidate();
      this.scheduleFrame(true);
    },
    scheduleFrame(force = false) {
      if (
        this.visible &&
        !this.frame &&
        (force ||
          this.fluidFps ||
          this.fluid.transitioning ||
          (this.panel === 'lyrics' && this.state.playing && this.lines.length))
      ) {
        this.frame = requestAnimationFrame(this.drawFrame);
      }
    },
    drawFrame(time) {
      this.frame = 0;
      if (!this.visible) return;
      if (this.fluidEnabled) {
        this.fluid.draw(time, {
          ...this.metrics,
          edge: modes[this.mode].edge,
          fps: this.fluidFps,
        });
      }
      this.syncClock(time);
      this.scheduleFrame();
    },
    syncClock(time, force = false) {
      if (!this.visible) return;
      const position = this.adapter.getPosition();
      if (force || time - this.lastPositionFrame >= 250) {
        this.position = position;
        this.lastPositionFrame = time;
      }
      if (this.panel !== 'lyrics' || !this.lines.length) return;
      const clock = position + this.offset;
      const line = lineAt(this.lines, clock);
      if (this.currentLine !== line) {
        this.wordNodes = null;
        this.currentLine = line;
        this.$nextTick(() => this.followLine(force));
      }
      if (line < 0) return;
      const words = this.lines[line].words;
      if (!words.length) return;
      if (!this.wordNodes) {
        const nodes = this.$refs.lyrics?.querySelectorAll(`[data-line="${line}"] .anp-word`);
        if (!nodes || nodes.length !== words.length) return;
        this.wordNodes = nodes;
      }
      this.wordNodes.forEach((node, index) => {
        const word = words[index];
        const fraction = clamp((clock - word.time) / Math.max(1, word.duration), 0, 1);
        const value = `${(fraction * 100).toFixed(1)}%`;
        if (node.style.getPropertyValue('--fill') !== value) {
          node.style.setProperty('--fill', value);
        }
      });
    },
    holdFollow() {
      this.motionController.interruptScroll();
      this.followPaused = true;
      this.followAfter = performance.now() + 3500;
      window.clearTimeout(this.followTimer);
      this.followTimer = window.setTimeout(() => {
        this.followAfter = 0;
        this.followPaused = false;
        this.followTimer = null;
        this.$nextTick(() => this.followLine());
      }, 3500);
    },
    resumeFollow() {
      window.clearTimeout(this.followTimer);
      this.followTimer = null;
      this.followAfter = 0;
      this.followPaused = false;
      this.$nextTick(() => this.followLine(false));
    },
    followLine(force = false) {
      if (
        !this.visible ||
        this.panel !== 'lyrics' ||
        (!force && performance.now() < this.followAfter)
      ) {
        return;
      }
      const area = this.$refs.lyrics;
      const row = area?.querySelector(`[data-line="${this.currentLine}"]`);
      if (!row || !area) return;
      const targetTop = row.offsetTop - area.clientHeight * 0.34;
      this.motionController.scrollTo(area, targetTop, {
        instant: this.reduced || force,
        duration: MOTION_TOKENS.durations.lyricLine,
      });
    },
    onPreviewInput(value) {
      this.preview = value;
    },
    seek(position) {
      this.preview = null;
      this.adapter.seek(position);
      this.syncClock(performance.now(), true);
    },
    seekLyric(time) {
      window.clearTimeout(this.followTimer);
      this.followTimer = null;
      this.followAfter = 0;
      this.followPaused = false;
      this.seek(Math.max(0, time - this.offset));
      this.$nextTick(() => this.followLine(true));
    },
    setPanel(panel) {
      this.panel = panel === this.panel ? 'lyrics' : panel;
      this.wordNodes = null;
      this.motionController.interruptScroll();
      if (this.unwatchQueue) {
        this.unwatchQueue();
        this.unwatchQueue = null;
      }
      if (this.panel === 'queue') {
        this.queuePage = 0;
        this.unwatchQueue = this.$store.watch(
          this.adapter.getQueue,
          queue => {
            this.queue = queue;
          },
          { immediate: true }
        );
      } else if (this.panel === 'lyrics') {
        this.$nextTick(() => {
          this.syncClock(performance.now(), true);
          this.followLine(true);
          this.scheduleFrame();
        });
      }
    },
    async loadQueueNames(items) {
      const request = {};
      this.queueNameRequest = request;
      if (!items.length || this.panel !== 'queue') return;
      this.queueNames = {};
      try {
        const response = await getTrackDetail(
          [...new Set(items.map(item => item.id))].join(',')
        );
        if (this.queueNameRequest !== request || this.panel !== 'queue') return;
        this.queueNames = Object.fromEntries(
          (response?.songs || []).map(song => [song.id, song.name])
        );
      } catch {
        // IDs remain available when metadata is offline.
      }
    },
    jumpTo(item) {
      return (item.kind === 'next'
        ? this.adapter.jumpToQueuedTrack
        : this.adapter.jumpToPlaylistTrack)(item.index, item.id);
    },
    moveItem(item, delta) {
      this.adapter.moveQueuedTrack(item.index, item.index + delta, item.id);
    },
    timeLabel(ms) {
      const seconds = Math.max(0, Math.floor((Number(ms) || 0) / 1000));
      return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    },
  },
};
</script>

<style scoped>
#apple-now-playing-page {
  --apple-now-playing-cover-max: min(42vh, 420px);
  --apple-now-playing-muted: rgba(246, 245, 250, 0.64);
  --anp-accent: var(--color-primary, #E94E62);
  position: fixed;
  inset: 0;
  isolation: isolate;
  z-index: 1000;
  display: grid;
  grid-template-rows: 44px minmax(0, 1fr) auto;
  gap: 12px;
  box-sizing: border-box;
  overflow: hidden;
  padding: 58px clamp(24px, 5vw, 72px) 24px;
  color: #f6f5fa;
  background: #14131a;
}

#apple-now-playing-page::after {
  position: absolute;
  z-index: -1;
  inset: 0;
  content: '';
  pointer-events: none;
  background: radial-gradient(
    circle at 26% 44%,
    rgba(16, 15, 22, 0.16),
    rgba(14, 13, 20, 0.62) 74%
  );
}

.anp-fluid,
.anp-cover-background {
  position: absolute;
  inset: 0;
  z-index: -2;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.anp-cover-background {
  background-position: center;
  background-size: cover;
  filter: blur(38px) brightness(0.38);
  transform: scale(1.08);
  transition: opacity 550ms cubic-bezier(0.22, 1, 0.36, 1);
}

.anp-toolbar {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  min-width: 0;
}

.anp-spacer {
  flex: 1;
}

.anp-layout {
  display: grid;
  grid-template-columns: minmax(300px, 0.88fr) minmax(0, 1.12fr);
  gap: clamp(28px, 6vw, 96px);
  width: min(100%, 1380px);
  height: 100%;
  min-height: 0;
  margin: auto;
  align-items: center;
}

.anp-main {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: clamp(16px, 2.2vh, 24px);
  min-width: 0;
  max-height: 100%;
  padding: 6px;
}

#apple-now-playing-page .apple-now-playing-cover-slot {
  width: 100%;
  padding: 4px 0;
}

#apple-now-playing-page .apple-now-playing-cover {
  border-radius: clamp(16px, 1.8vw, 24px);
  background: rgba(255, 255, 255, 0.08);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.44);
  transform: scale(0.94);
  transition: transform 420ms cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 420ms cubic-bezier(0.22, 1, 0.36, 1);
}

#apple-now-playing-page.is-playing .apple-now-playing-cover {
  transform: scale(1);
  box-shadow: 0 32px 84px rgba(0, 0, 0, 0.52);
}

.anp-cover-layer {
  width: 100%;
  height: 100%;
  object-fit: cover;
  position: absolute;
  inset: 0;
}

.anp-cover-outgoing {
  z-index: 1;
  pointer-events: none;
}

.anp-cover-active {
  z-index: 2;
}

#apple-now-playing-page .apple-now-playing-meta {
  width: min(100%, var(--apple-now-playing-cover-max));
  display: flex;
  align-items: center;
  gap: 10px;
}

#apple-now-playing-page .apple-now-playing-track {
  flex: 1;
  min-width: 0;
}

#apple-now-playing-page .apple-now-playing-title {
  overflow: hidden;
  font-size: clamp(20px, 2.1vw, 30px);
  font-weight: 720;
  letter-spacing: -0.025em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.anp-artist {
  margin-top: 4px;
  font-size: 14px;
  overflow: hidden;
  color: var(--apple-now-playing-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.anp-meta-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.anp-lyrics-stage {
  position: relative;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.anp-panel {
  position: relative;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior: contain;
  scrollbar-width: none;
}

.anp-panel::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.anp-lyrics {
  padding: 16vh 4% 28vh 2%;
  mask-image: linear-gradient(
    to bottom,
    transparent 0%,
    #000 16%,
    #000 84%,
    transparent 100%
  );
  -webkit-mask-image: linear-gradient(
    to bottom,
    transparent 0%,
    #000 16%,
    #000 84%,
    transparent 100%
  );
}

.anp-lyrics-empty {
  display: grid;
  place-items: center;
  padding: 0;
  mask-image: none;
  -webkit-mask-image: none;
}

.anp-status {
  color: var(--apple-now-playing-muted);
}

.anp-lyrics button.anp-line {
  display: block;
  width: 100%;
  padding: 0.36em 0.38em;
  border-radius: 12px;
  color: rgba(246, 245, 250, 0.32);
  font-size: clamp(20px, 2.3vw, 34px);
  font-weight: 660;
  line-height: 1.25;
  text-align: left;
  overflow-wrap: anywhere;
  transition: color 220ms cubic-bezier(0.2, 0, 0, 1),
    opacity 220ms ease,
    transform 320ms cubic-bezier(0.22, 1, 0.36, 1),
    text-shadow 220ms ease;
}

.anp-line.backing {
  text-align: right !important;
}

.anp-line.near {
  color: rgba(246, 245, 250, 0.58) !important;
}

.anp-line.passed {
  color: rgba(246, 245, 250, 0.26);
}

.anp-line.current {
  color: #ffffff !important;
  transform: translate3d(6px, 0, 0);
  transform-origin: left center;
  text-shadow: 0 0 22px rgba(255, 255, 255, 0.22);
}

.anp-line small {
  display: block;
  margin-top: 0.28em;
  color: rgba(246, 245, 250, 0.62);
  font-size: 0.48em;
  font-weight: 440;
  line-height: 1.45;
}

.anp-line .anp-roman {
  margin-top: 0.14em;
  color: rgba(246, 245, 250, 0.42);
  font-size: 0.38em;
}

.anp-original {
  white-space: pre-wrap;
}

.anp-line.current .anp-word {
  color: transparent;
  background: linear-gradient(
    90deg,
    #ffffff var(--fill, 0%),
    rgba(246, 245, 250, 0.44) calc(var(--fill, 0%) + 6%)
  );
  background-clip: text;
  -webkit-background-clip: text;
  filter: drop-shadow(0 0 10px rgba(255, 255, 255, 0.2));
}

.anp-follow-resume {
  position: absolute;
  right: 12px;
  bottom: 14px;
  padding: 7px 14px !important;
  border-radius: 999px !important;
  background: rgba(255, 255, 255, 0.14) !important;
  border: 1px solid rgba(255, 255, 255, 0.16) !important;
  backdrop-filter: blur(12px);
  font-size: 12px;
  font-weight: 600;
  color: #ffffff;
}

.anp-settings {
  display: flex;
  flex-direction: column;
  align-self: center;
  height: auto;
  gap: 14px;
  max-height: 100%;
  padding: 24px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 20px;
  background: rgba(24, 23, 32, 0.56);
  backdrop-filter: blur(18px);
}

.anp-settings h2,
.anp-queue h2 {
  margin: 0 0 8px;
  font-size: 20px;
  letter-spacing: -0.02em;
}

.anp-settings label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  color: var(--apple-now-playing-muted);
}

.anp-settings select,
.anp-settings input[type='number'] {
  max-width: 12em;
  padding: 7px 9px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 9px;
  color: #f6f5fa;
  background: rgba(255, 255, 255, 0.08);
}

.anp-settings option {
  color: #202027;
}

.anp-queue {
  align-self: center;
  height: auto;
  max-height: 82%;
  padding: 20px 18px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 20px;
  background: rgba(24, 23, 32, 0.56);
  backdrop-filter: blur(18px);
}

.anp-queue ol {
  display: grid;
  gap: 4px;
  padding-inline-start: 2em;
}

.anp-queue li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto auto;
  align-items: center;
  gap: 4px;
  border-radius: 10px;
}

.anp-queue li.current {
  background: rgba(255, 255, 255, 0.12);
}

.anp-queue-track {
  overflow: hidden;
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.anp-queue-pages {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
}

/* Bottom Unified Control Dock */
.anp-dock {
  width: min(100%, 1040px);
  margin: 4px auto 0;
  padding: 12px 20px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(22px);
  -webkit-backdrop-filter: blur(22px);
  display: grid;
  gap: 8px;
}

.anp-progress-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
}

.anp-time {
  color: var(--apple-now-playing-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  min-width: 36px;
}

.anp-progress-wrap input[type='range'] {
  flex: 1;
}

.anp-dock-controls {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 12px;
}

.anp-dock-left {
  display: flex;
  align-items: center;
  justify-content: flex-start;
}

.anp-dock-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px !important;
  font-size: 12px;
  font-weight: 600;
}

.anp-dock-chip .svg-icon {
  width: 15px !important;
  height: 15px !important;
}

.anp-transport {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}

.anp-volume {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  color: var(--apple-now-playing-muted);
}

.anp-volume input {
  max-width: 132px;
}

#apple-now-playing-page button {
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 8px;
  color: inherit;
  background: transparent;
  cursor: pointer;
  transition: background 140ms ease,
    border-color 140ms ease,
    transform 130ms cubic-bezier(0.2, 0, 0, 1);
}

#apple-now-playing-page button:hover {
  border-color: rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.11);
}

#apple-now-playing-page button:active {
  transform: scale(0.95);
}

#apple-now-playing-page button:focus-visible {
  outline: 2px solid rgba(246, 245, 250, 0.86);
  outline-offset: 2px;
}

#apple-now-playing-page button[aria-pressed='true'] {
  background: rgba(255, 255, 255, 0.16);
  color: #ffffff;
}

#apple-now-playing-page button:disabled {
  opacity: 0.4;
  cursor: default;
}

#apple-now-playing-page .svg-icon {
  width: 19px;
  height: 19px;
}

#apple-now-playing-page .anp-play {
  padding: 10px;
  border-radius: 50%;
  background: #ffffff;
  color: #14131a;
}

#apple-now-playing-page .anp-play:hover {
  background: var(--anp-accent);
  color: #ffffff;
  border-color: transparent;
}

#apple-now-playing-page .anp-play .svg-icon {
  width: 24px;
  height: 24px;
}

#apple-now-playing-page input[type='range'] {
  width: 100%;
  min-width: 0;
  accent-color: #ffffff;
  cursor: pointer;
}

@media (max-height: 760px) {
  #apple-now-playing-page {
    --apple-now-playing-cover-max: min(35vh, 360px);
    padding-top: 52px;
  }
  .anp-layout {
    gap: clamp(24px, 5vw, 64px);
  }
  .anp-main {
    gap: 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  #apple-now-playing-page *,
  #apple-now-playing-page *::before,
  #apple-now-playing-page *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
</style>
