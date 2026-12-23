<template>
  <span
    class="progressive-image"
    :class="{
      'is-loaded': loaded,
      'is-error': errored,
      'is-mosaic-reveal-complete': mosaicRevealComplete,
      'keep-preview-fallback': keepPreviewFallback,
      'is-img-fx-effect': useImgFxLoader,
    }"
    :style="rootStyle"
  >
    <img
      v-if="previewSrc && shouldLoadImage"
      class="progressive-image__preview"
      :src="previewSrc"
      alt=""
      loading="eager"
      aria-hidden="true"
      @load="previewLoaded = true"
    />
    <span
      v-if="showCircleLoader"
      class="progressive-image__circle-loader"
      aria-hidden="true"
    >
      <CircleLoader :size="circleLoaderSize" />
    </span>
    <span
      v-if="showImgFxLoader"
      class="progressive-image__img-fx"
      :style="mosaicStyle"
      aria-hidden="true"
    >
      <span
        v-for="(tile, index) in mosaicRevealTiles"
        :key="`img-fx-${tile.key}`"
        class="progressive-image__img-fx-tile"
        :style="imgFxTileStyle(tile, index)"
      ></span>
    </span>
    <span
      v-else-if="showMosaicLoader"
      class="progressive-image__mosaic"
      :class="`variant-${mosaicRevealPreset}`"
      :style="mosaicStyle"
      aria-hidden="true"
    >
      <span
        v-for="(tile, index) in mosaicRevealTiles"
        :key="tile.key"
        class="progressive-image__mosaic-tile"
        :style="mosaicTileStyle(tile, index)"
      ></span>
    </span>
    <img
      v-if="shouldLoadImage && src"
      :key="src"
      :src="src"
      :alt="alt"
      :loading="loading"
      :class="imgClass"
      :style="imageStyle"
      @load="handleLoad"
      @error="handleError"
      @transitionend="handleImageTransitionEnd"
    />
  </span>
</template>

<script>
import { mapState } from 'vuex';
import CircleLoader from '@/components/CircleLoader.vue';
import {
  getSquareLoaderLayout,
  isSquareLoaderVariant,
} from '@/utils/squareLoaderLayouts';

const HIGH_RES_CLEAR_DURATION = 920;
const HIGH_RES_CLEAR_FALLBACK_DELAY = HIGH_RES_CLEAR_DURATION + 160;

export default {
  name: 'ProgressiveImage',
  components: { CircleLoader },
  props: {
    src: {
      type: String,
      required: true,
    },
    alt: {
      type: String,
      default: '',
    },
    loading: {
      type: String,
      default: 'lazy',
    },
    imageStyle: {
      type: Object,
      default: () => ({}),
    },
    imgClass: {
      type: [String, Object, Array],
      default: '',
    },
    loaderVariant: {
      type: String,
      default: 'mosaic',
    },
    eager: {
      type: Boolean,
      default: false,
    },
    keepPreviewFallback: {
      type: Boolean,
      default: false,
    },
  },
  data() {
    return {
      loaded: false,
      mosaicRevealComplete: false,
      mosaicRevealTimer: null,
      previewLoaded: false,
      errored: false,
      inViewport: false,
      observer: null,
    };
  },
  computed: {
    ...mapState(['settings']),
    shouldLoadImage() {
      return this.eager || this.inViewport || this.loading === 'eager';
    },
    previewSrc() {
      return this.createPreviewSrc(this.src);
    },
    useCircleLoader() {
      return this.loaderVariant === 'circle-1';
    },
    showCircleLoader() {
      return this.useCircleLoader && !this.loaded && !this.errored;
    },
    useImgFxLoader() {
      return this.loaderVariant === 'img-fx';
    },
    showImgFxLoader() {
      return (
        this.useImgFxLoader &&
        this.previewSrc &&
        this.shouldLoadImage &&
        !this.mosaicRevealComplete &&
        !this.errored
      );
    },
    showMosaicLoader() {
      return (
        this.previewSrc &&
        this.shouldLoadImage &&
        !this.useCircleLoader &&
        !this.useImgFxLoader &&
        !this.mosaicRevealComplete &&
        !this.errored
      );
    },
    circleLoaderSize() {
      const width = parseFloat(this.imageStyle?.width);
      if (!Number.isFinite(width)) return 42;
      return Math.max(24, Math.min(58, Math.round(width * 0.22)));
    },
    mosaicRevealPreset() {
      const value = this.settings?.loadingMotionPreset;
      return isSquareLoaderVariant(value) ? value : 'square-5';
    },
    mosaicRevealLayout() {
      return getSquareLoaderLayout(this.mosaicRevealPreset);
    },
    mosaicRevealDuration() {
      const value = Number(this.settings?.loadingMotionDuration);
      if (!Number.isFinite(value)) return 520;
      return Math.min(1200, Math.max(240, value));
    },
    mosaicRevealTiles() {
      const layout = this.mosaicRevealLayout;
      const orderedKeys = new Set();
      const ordered = layout.blocks.map(block => {
        const key = `${block.row}-${block.col}`;
        orderedKeys.add(key);
        return { ...block, key };
      });
      for (let row = 1; row <= layout.rows; row += 1) {
        for (let col = 1; col <= layout.cols; col += 1) {
          const key = `${row}-${col}`;
          if (!orderedKeys.has(key)) ordered.push({ row, col, key });
        }
      }
      return ordered;
    },
    mosaicStyle() {
      const layout = this.mosaicRevealLayout;
      return {
        gridTemplateColumns: `repeat(${layout.cols}, 1fr)`,
        gridTemplateRows: `repeat(${layout.rows}, 1fr)`,
        '--progressive-mosaic-duration': `${this.mosaicRevealDuration}ms`,
      };
    },
    rootStyle() {
      const { width, height, borderRadius } = this.imageStyle || {};
      return {
        width,
        height,
        borderRadius,
      };
    },
  },
  watch: {
    src() {
      this.clearMosaicRevealTimer();
      this.loaded = false;
      this.mosaicRevealComplete = false;
      this.previewLoaded = false;
      this.errored = false;
      this.inViewport = this.eager || this.loading === 'eager';
      this.$nextTick(this.observeVisibility);
    },
  },
  mounted() {
    this.inViewport = this.eager || this.loading === 'eager';
    this.observeVisibility();
  },
  beforeDestroy() {
    this.clearMosaicRevealTimer();
    this.disconnectObserver();
  },
  methods: {
    observeVisibility() {
      if (this.inViewport || typeof IntersectionObserver === 'undefined') {
        this.inViewport = true;
        return;
      }
      this.disconnectObserver();
      this.observer = new IntersectionObserver(
        entries => {
          if (entries.some(entry => entry.isIntersecting)) {
            this.inViewport = true;
            this.disconnectObserver();
          }
        },
        { rootMargin: '96px 0px', threshold: 0.01 }
      );
      this.observer.observe(this.$el);
    },
    disconnectObserver() {
      if (!this.observer) return;
      this.observer.disconnect();
      this.observer = null;
    },
    clearMosaicRevealTimer() {
      if (!this.mosaicRevealTimer) return;
      window.clearTimeout(this.mosaicRevealTimer);
      this.mosaicRevealTimer = null;
    },
    scheduleMosaicRevealComplete() {
      this.clearMosaicRevealTimer();
      this.mosaicRevealTimer = window.setTimeout(() => {
        this.completeMosaicReveal();
        this.mosaicRevealTimer = null;
      }, HIGH_RES_CLEAR_FALLBACK_DELAY);
    },
    completeMosaicReveal() {
      if (this.mosaicRevealComplete) return;
      this.mosaicRevealComplete = true;
    },
    createPreviewSrc(src) {
      if (!src) return '';
      const previewSize = 32;
      const cleaned = src.replace(/([?&])param=\d+y\d+/, '$1param=32y32');
      if (cleaned !== src) return cleaned;
      const separator = src.includes('?') ? '&' : '?';
      return `${src}${separator}param=${previewSize}y${previewSize}`;
    },
    handleLoad(event) {
      this.loaded = true;
      this.mosaicRevealComplete = this.useCircleLoader || !this.previewSrc;
      if (!this.mosaicRevealComplete) this.scheduleMosaicRevealComplete();
      this.errored = false;
      this.$emit('load', event);
    },
    handleImageTransitionEnd(event) {
      if (
        event.propertyName !== 'filter' ||
        !this.loaded ||
        this.useCircleLoader ||
        !this.previewSrc
      ) {
        return;
      }
      this.clearMosaicRevealTimer();
      this.completeMosaicReveal();
    },
    handleError(event) {
      this.clearMosaicRevealTimer();
      this.loaded = false;
      this.mosaicRevealComplete = true;
      this.errored = true;
      this.$emit('error', event);
    },
    mosaicTileStyle(tile, index) {
      const layout = this.mosaicRevealLayout;
      const x =
        layout.cols > 1 ? ((tile.col - 1) / (layout.cols - 1)) * 100 : 0;
      const y =
        layout.rows > 1 ? ((tile.row - 1) / (layout.rows - 1)) * 100 : 0;
      return {
        gridRow: tile.row,
        gridColumn: tile.col,
        backgroundImage: `url("${this.previewSrc}")`,
        backgroundSize: `${layout.cols * 100}% ${layout.rows * 100}%`,
        backgroundPosition: `${x}% ${y}%`,
        animationDelay: `calc(${index} * var(--progressive-mosaic-duration) / ${
          this.mosaicRevealTiles.length + 3
        })`,
      };
    },
    imgFxTileStyle(tile, index) {
      return {
        ...this.mosaicTileStyle(tile, index),
        animationDelay: `calc(${index} * var(--progressive-mosaic-duration) / ${
          this.mosaicRevealTiles.length + 7
        })`,
      };
    },
  },
};
</script>

<style lang="scss" scoped>
.progressive-image {
  position: relative;
  display: block;
  overflow: hidden;
  width: 100%;
  aspect-ratio: 1 / 1;
  border-radius: 12px;
  background: var(--color-secondary-bg);
  contain: paint;
  transform: translateZ(0);
}

.progressive-image__preview,
.progressive-image__circle-loader,
.progressive-image__mosaic,
.progressive-image__img-fx,
img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border-radius: inherit;
}

.progressive-image__circle-loader {
  z-index: 4;
  display: grid;
  place-items: center;
  border-radius: inherit;
  background: radial-gradient(circle, rgba(0, 0, 0, 0.1), rgba(0, 0, 0, 0.22));
  backdrop-filter: blur(10px);
  opacity: 1;
  transition: opacity 0.34s ease;
  pointer-events: none;
}

.progressive-image__mosaic {
  z-index: 3;
  display: grid;
  overflow: hidden;
  opacity: 1;
  pointer-events: none;
}

.progressive-image__img-fx {
  z-index: 4;
  display: grid;
  overflow: hidden;
  opacity: 1;
  pointer-events: none;
  mix-blend-mode: screen;

  &::before,
  &::after {
    content: '';
    position: absolute;
    inset: -12%;
    border-radius: inherit;
    pointer-events: none;
  }

  &::before {
    background: linear-gradient(
      105deg,
      rgba(255, 255, 255, 0) 0%,
      rgba(255, 255, 255, 0.36) 45%,
      rgba(255, 255, 255, 0.08) 54%,
      rgba(255, 255, 255, 0) 70%
    );
    filter: blur(10px);
    transform: translateX(-70%);
    animation: progressiveImgFxSweep 1.28s cubic-bezier(0.22, 0.9, 0.25, 1)
      infinite;
  }

  &::after {
    background:
      radial-gradient(circle at 24% 32%, rgba(255, 255, 255, 0.28), transparent 24%),
      radial-gradient(circle at 78% 68%, rgba(255, 255, 255, 0.18), transparent 28%);
    opacity: 0.34;
    animation: progressiveImgFxPulse 1.6s ease-in-out infinite;
  }
}

.progressive-image__mosaic-tile {
  display: block;
  background-repeat: no-repeat;
  image-rendering: pixelated;
  transform: scale(1.03);
  animation: progressiveMosaicWaiting 1.45s cubic-bezier(0.22, 0.9, 0.25, 1)
    infinite;
}

.progressive-image__img-fx-tile {
  display: block;
  background-repeat: no-repeat;
  image-rendering: auto;
  opacity: 0.16;
  filter: blur(1.5px) saturate(1.18) contrast(1.06);
  transform: scale(1.12);
  animation: progressiveImgFxPixel 1.2s steps(5, end) infinite;
}

.progressive-image__preview {
  z-index: 1;
  display: block;
  object-fit: cover;
  user-select: none;
  opacity: 1;
  filter: saturate(0.88) contrast(0.92);
  image-rendering: pixelated;
  transform: scale(1.08);
  transition: opacity 0.72s cubic-bezier(0.22, 0.9, 0.25, 1),
    filter 0.72s cubic-bezier(0.22, 0.9, 0.25, 1),
    transform 0.92s cubic-bezier(0.22, 0.9, 0.25, 1);
}

.is-img-fx-effect {
  .progressive-image__preview {
    filter: blur(18px) saturate(1.08) contrast(0.96);
    image-rendering: auto;
    transform: scale(1.16);
  }
}

img:not(.progressive-image__preview) {
  z-index: 2;
  display: block;
  object-fit: cover;
  user-select: none;
  opacity: 0;
  filter: blur(18px) saturate(0.82) contrast(0.88);
  transform: scale(1.035);
  transition: opacity 0.72s cubic-bezier(0.22, 0.9, 0.25, 1),
    filter 0.92s cubic-bezier(0.22, 0.9, 0.25, 1),
    transform 0.92s cubic-bezier(0.22, 0.9, 0.25, 1);
}

.is-loaded {
  .progressive-image__circle-loader {
    opacity: 0;
  }

  .progressive-image__preview {
    opacity: 0;
    filter: blur(8px) saturate(1) contrast(1);
    transform: scale(1.02);
  }

  img:not(.progressive-image__preview) {
    opacity: 1;
    filter: blur(0) saturate(1) contrast(1);
    transform: scale(1);
  }
}

.is-mosaic-reveal-complete {
  .progressive-image__mosaic,
  .progressive-image__img-fx {
    opacity: 0;
  }
}

.is-loaded.keep-preview-fallback {
  .progressive-image__preview {
    opacity: 1;
    filter: saturate(0.88) contrast(0.92);
    transform: scale(1.08);
  }
}

@keyframes progressiveMosaicWaiting {
  0%,
  100% {
    opacity: 0.72;
    filter: saturate(0.86) contrast(0.92);
    transform: scale(1.03);
  }
  48% {
    opacity: 1;
    filter: saturate(1.04) contrast(1.02);
    transform: scale(1.08);
  }
}

@keyframes progressiveImgFxPixel {
  0%,
  100% {
    opacity: 0.1;
    filter: blur(2px) saturate(1.08) contrast(0.96);
    transform: scale(1.08);
  }
  42% {
    opacity: 0.32;
    filter: blur(0.5px) saturate(1.24) contrast(1.12);
    transform: scale(1.18);
  }
  72% {
    opacity: 0.18;
    filter: blur(1px) saturate(1.16) contrast(1.04);
    transform: scale(1.12);
  }
}

@keyframes progressiveImgFxSweep {
  0% {
    opacity: 0;
    transform: translateX(-75%);
  }
  18%,
  64% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translateX(75%);
  }
}

@keyframes progressiveImgFxPulse {
  0%,
  100% {
    opacity: 0.22;
    transform: scale(1);
  }
  50% {
    opacity: 0.42;
    transform: scale(1.04);
  }
}

.is-error {
  background: linear-gradient(
      135deg,
      rgba(180, 180, 180, 0.16),
      rgba(100, 100, 100, 0.1)
    ),
    var(--color-secondary-bg);

  .progressive-image__preview {
    opacity: 0.5;
  }
}
</style>
