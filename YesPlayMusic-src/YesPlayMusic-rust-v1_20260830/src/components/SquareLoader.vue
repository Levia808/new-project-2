<template>
  <div
    class="square-loader"
    :class="[`variant-${variant}`]"
    :style="loaderStyle"
    role="status"
    aria-label="Loading"
  >
    <span
      v-for="(block, index) in blocks"
      :key="`${variant}-${index}`"
      class="square-loader__block"
      :style="blockStyle(block, index)"
    ></span>
  </div>
</template>

<script>
import { getSquareLoaderLayout } from '@/utils/squareLoaderLayouts';

export default {
  name: 'SquareLoader',
  props: {
    variant: {
      type: String,
      default: 'square-5',
    },
    size: {
      type: Number,
      default: 42,
    },
    color: {
      type: String,
      default: 'var(--color-primary)',
    },
    duration: {
      type: Number,
      default: 1050,
    },
  },
  computed: {
    layout() {
      return getSquareLoaderLayout(this.variant);
    },
    blocks() {
      return this.layout.blocks;
    },
    loaderStyle() {
      return {
        '--square-loader-size': `${this.size}px`,
        '--square-loader-color': this.color,
        '--square-loader-duration': `${this.duration}ms`,
        gridTemplateColumns: `repeat(${this.layout.cols}, 1fr)`,
        gridTemplateRows: `repeat(${this.layout.rows}, 1fr)`,
      };
    },
  },
  methods: {
    blockStyle(block, index) {
      return {
        gridRow: block.row,
        gridColumn: block.col,
        animationDelay: `${index * 90}ms`,
      };
    },
  },
};
</script>

<style lang="scss" scoped>
.square-loader {
  display: grid;
  gap: calc(var(--square-loader-size) / 8);
  width: var(--square-loader-size);
  height: var(--square-loader-size);
  align-items: stretch;
  justify-items: stretch;
  contain: layout paint;
}

.square-loader__block {
  display: block;
  border-radius: 25%;
  background: var(--square-loader-color);
  opacity: 0.34;
  transform: scale(0.62);
  animation: squareLoaderPulse var(--square-loader-duration)
    cubic-bezier(0.22, 0.9, 0.25, 1) infinite;
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.04) inset;
}

.variant-square-11 .square-loader__block {
  border-radius: 18%;
}

.variant-square-12 .square-loader__block {
  border-radius: 16%;
}

@keyframes squareLoaderPulse {
  0%,
  100% {
    opacity: 0.24;
    transform: scale(0.58);
  }
  45% {
    opacity: 1;
    transform: scale(1);
  }
}
</style>
