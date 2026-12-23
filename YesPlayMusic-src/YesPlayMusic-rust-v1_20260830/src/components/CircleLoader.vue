<template>
  <span
    class="circle-loader"
    :style="loaderStyle"
    role="status"
    aria-label="Loading"
  >
    <span
      v-for="index in 8"
      :key="index"
      class="circle-loader__dot"
      :style="dotStyle(index)"
    ></span>
  </span>
</template>

<script>
export default {
  name: 'CircleLoader',
  props: {
    size: {
      type: Number,
      default: 48,
    },
    color: {
      type: String,
      default: 'rgba(255, 255, 255, 0.92)',
    },
    duration: {
      type: Number,
      default: 980,
    },
  },
  computed: {
    loaderStyle() {
      return {
        '--circle-loader-size': `${this.size}px`,
        '--circle-loader-color': this.color,
        '--circle-loader-duration': `${this.duration}ms`,
      };
    },
  },
  methods: {
    dotStyle(index) {
      return {
        transform: `rotate(${(index - 1) * 45}deg) translateY(-42%)`,
        animationDelay: `${(index - 1) * 80}ms`,
      };
    },
  },
};
</script>

<style lang="scss" scoped>
.circle-loader {
  position: relative;
  display: inline-block;
  width: var(--circle-loader-size);
  height: var(--circle-loader-size);
  contain: layout paint;
}

.circle-loader__dot {
  position: absolute;
  inset: 0;
  margin: auto;
  width: calc(var(--circle-loader-size) * 0.13);
  height: calc(var(--circle-loader-size) * 0.13);
  border-radius: 999px;
  background: var(--circle-loader-color);
  opacity: 0.22;
  transform-origin: center center;
  animation: circleLoaderPulse var(--circle-loader-duration)
    cubic-bezier(0.22, 0.9, 0.25, 1) infinite;
}

@keyframes circleLoaderPulse {
  0%,
  100% {
    opacity: 0.2;
    filter: blur(0);
  }
  45% {
    opacity: 1;
    filter: blur(0.2px);
  }
}
</style>
