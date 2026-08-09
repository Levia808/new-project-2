<template>
  <div
    ref="scroller"
    class="virtual-list"
    :style="scrollerStyle"
    @scroll.passive="handleScroll"
  >
    <div class="virtual-list-spacer" :style="spacerStyle">
      <div class="virtual-list-window" :style="windowStyle">
        <template v-for="entry in visibleEntries">
          <slot :item="entry.item" :index="entry.index" />
        </template>
      </div>
    </div>
  </div>
</template>

<script>
const clamp = (value, min, max) => Math.min(Math.max(value, min), max);

export default {
  name: 'VirtualList',
  props: {
    items: {
      type: Array,
      default: () => [],
    },
    itemSize: {
      type: Number,
      default: 64,
    },
    keeps: {
      type: Number,
      default: 40,
    },
    bench: {
      type: Number,
      default: 6,
    },
    height: {
      type: [Number, String],
      default: '100%',
    },
    initialOffset: {
      type: Number,
      default: 0,
    },
  },
  data() {
    return {
      scrollTop: 0,
      viewportHeight: 0,
      resizeFrame: null,
    };
  },
  computed: {
    resolvedHeight() {
      return typeof this.height === 'number' ? `${this.height}px` : this.height;
    },
    scrollerStyle() {
      return {
        height: this.resolvedHeight,
      };
    },
    totalHeight() {
      return this.items.length * this.itemSize;
    },
    startIndex() {
      const raw = Math.floor(this.scrollTop / this.itemSize) - this.bench;
      return clamp(raw, 0, Math.max(this.items.length - 1, 0));
    },
    endIndex() {
      const visibleCount = Math.ceil(this.viewportHeight / this.itemSize);
      const desired = Math.max(this.keeps, visibleCount + this.bench * 2);
      return clamp(this.startIndex + desired, 0, this.items.length);
    },
    offsetTop() {
      return this.startIndex * this.itemSize;
    },
    visibleEntries() {
      return this.items.slice(this.startIndex, this.endIndex).map((item, i) => ({
        item,
        index: this.startIndex + i,
      }));
    },
    spacerStyle() {
      return {
        height: `${this.totalHeight}px`,
      };
    },
    windowStyle() {
      return {
        transform: `translate3d(0, ${this.offsetTop}px, 0)`,
      };
    },
  },
  watch: {
    items() {
      this.$nextTick(this.refresh);
    },
    itemSize() {
      this.$nextTick(this.refresh);
    },
  },
  mounted() {
    this.refresh();
    window.addEventListener('resize', this.requestRefresh, { passive: true });
    this.$nextTick(() => this.scrollToOffset(this.initialOffset));
  },
  beforeDestroy() {
    window.removeEventListener('resize', this.requestRefresh);
    if (this.resizeFrame) window.cancelAnimationFrame(this.resizeFrame);
  },
  methods: {
    requestRefresh() {
      if (this.resizeFrame) return;
      this.resizeFrame = window.requestAnimationFrame(() => {
        this.resizeFrame = null;
        this.refresh();
      });
    },
    refresh() {
      const el = this.$refs.scroller;
      if (!el) return;
      this.viewportHeight = el.clientHeight;
      this.scrollTop = el.scrollTop;
    },
    handleScroll() {
      const el = this.$refs.scroller;
      if (!el) return;
      this.scrollTop = el.scrollTop;
      this.$emit('scroll', {
        scrollTop: el.scrollTop,
        scrollHeight: el.scrollHeight,
        clientHeight: el.clientHeight,
      });
    },
    getScrollOffset() {
      const el = this.$refs.scroller;
      return el ? el.scrollTop : this.scrollTop;
    },
    scrollToOffset(offset = 0) {
      const el = this.$refs.scroller;
      if (!el) return;
      el.scrollTop = clamp(Number(offset) || 0, 0, this.totalHeight);
      this.handleScroll();
    },
    scrollToIndex(index = 0) {
      this.scrollToOffset((Number(index) || 0) * this.itemSize);
    },
  },
};
</script>

<style lang="scss" scoped>
.virtual-list {
  min-height: 260px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(255, 255, 255, 0.18) transparent;
}

.virtual-list::-webkit-scrollbar {
  width: 6px;
}

.virtual-list::-webkit-scrollbar-track {
  background: transparent;
}

.virtual-list::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
}

.virtual-list-spacer {
  position: relative;
  min-width: 0;
}

.virtual-list-window {
  position: absolute;
  top: 0;
  right: 0;
  left: 0;
  min-width: 0;
  will-change: transform;
}
</style>
