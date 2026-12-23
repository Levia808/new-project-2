<template>
  <div class="context-menu">
    <el-popover
      ref="popover"
      :visible="showMenu"
      trigger="manual"
      placement="bottom-start"
      :offset="4"
      width="max-content"
      :show-arrow="false"
      :teleported="true"
      popper-class="aria-context-popper"
      @update:visible="handleVisibleChange"
    >
      <template #reference>
        <span
          class="context-menu-anchor"
          :style="{ top: top, left: left }"
          aria-hidden="true"
        ></span>
      </template>
      <div
        v-if="showMenu"
        ref="menu"
        class="menu"
        role="menu"
        tabindex="-1"
        @blur="deferCloseMenu"
        @click="closeMenu"
        @keydown.esc.stop.prevent="closeMenu"
      >
        <slot></slot>
      </div>
    </el-popover>
  </div>
</template>

<script>
import { ElPopover } from 'element-plus';
import 'element-plus/es/components/popover/style/css';

export default {
  name: 'ContextMenu',
  components: { ElPopover },
  data() {
    return {
      showMenu: false,
      top: '0px',
      left: '0px',
    };
  },
  beforeDestroy() {
    this.removeDismissListeners();
    if (this.showMenu) this.$store.commit('enableScrolling', true);
  },
  methods: {
    closeMenu() {
      if (!this.showMenu) return;
      this.showMenu = false;
      this.removeDismissListeners();
      if (typeof this.$parent.closeMenu === 'function') {
        this.$parent.closeMenu();
      }
      this.$store.commit('enableScrolling', true);
    },
    deferCloseMenu() {
      window.setTimeout(() => {
        if (
          this.showMenu &&
          !this.$refs.menu?.contains(document.activeElement)
        ) {
          this.closeMenu();
        }
      }, 80);
    },
    handleDocumentPointerDown(event) {
      const isNestedMenuContent = event.target
        ?.closest?.('.aria-context-menu-portal');
      if (
        !this.$refs.menu?.contains(event.target) &&
        !this.$el.contains(event.target) &&
        !isNestedMenuContent
      ) {
        this.closeMenu();
      }
    },
    handleDocumentKeydown(event) {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      this.closeMenu();
    },
    addDismissListeners() {
      document.addEventListener(
        'pointerdown',
        this.handleDocumentPointerDown,
        true
      );
      document.addEventListener('keydown', this.handleDocumentKeydown, true);
    },
    removeDismissListeners() {
      document.removeEventListener(
        'pointerdown',
        this.handleDocumentPointerDown,
        true
      );
      document.removeEventListener('keydown', this.handleDocumentKeydown, true);
    },
    handleVisibleChange(visible) {
      if (!visible && this.showMenu) this.closeMenu();
    },
    openMenu(event) {
      event.preventDefault();
      this.top = `${Math.max(0, event.clientY ?? event.y)}px`;
      this.left = `${Math.max(0, event.clientX ?? event.x)}px`;
      this.showMenu = true;
      this.addDismissListeners();
      this.$store.commit('enableScrolling', false);
      this.$nextTick(() => {
        this.$refs.menu?.focus();
        this.$refs.popover?.popperRef?.update?.();
      });
    },
  },
};
</script>

<style lang="scss">
.context-menu {
  width: 0;
  height: 0;
  user-select: none;
}

.context-menu-anchor {
  position: fixed;
  width: 0;
  height: 0;
  opacity: 0;
  pointer-events: none;
}

.aria-context-popper.el-popover {
  --el-popover-bg-color: var(--color-body-bg);
  --el-popover-border-color: var(--color-secondary-bg-for-transparent);
  --el-popover-border-radius: 8px;
  --el-popover-padding: 5px;
  --el-popover-padding-large: 5px;
  max-width: min(260px, calc(100vw - 16px));
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.2);
  -webkit-app-region: no-drag;
}

.aria-context-popper .menu {
  min-width: 168px;
  max-width: 260px;
  max-height: calc(100vh - 24px);
  overflow: auto;
  list-style: none;
  user-select: none;
}

.aria-context-popper .menu:focus {
  outline: none;
}

.aria-context-popper .item,
.aria-context-popper .codex-radar-background-action {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  min-height: 34px;
  box-sizing: border-box;
  padding: 7px 9px;
  border-radius: 6px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 500;
  line-height: 1.35;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease,
    transform 140ms ease;
}

.aria-context-popper .item {
  width: 100%;
  border: 0;
  background: transparent;
  font-family: inherit;
  text-align: left;
}

.aria-context-popper .item:hover,
.aria-context-popper .item:focus-visible,
.aria-context-popper .codex-radar-background-action:hover,
.aria-context-popper .codex-radar-background-action:focus-visible {
  background: var(--color-secondary-bg-for-transparent);
  color: var(--color-text);
  outline: none;
}

.aria-context-popper .item:active,
.aria-context-popper .codex-radar-background-action:active {
  transform: scale(0.99);
}

.aria-context-popper .item .svg-icon {
  flex: 0 0 15px;
  width: 15px;
  height: 15px;
  color: var(--color-secondary);
}

.playlist-background-popper.el-popover {
  --el-popover-bg-color: var(--color-body-bg);
  --el-popover-border-color: var(--color-secondary-bg-for-transparent);
  --el-popover-border-radius: 8px;
  --el-popover-padding: 5px;
  --el-popover-padding-large: 5px;
  max-width: calc(100vw - 16px);
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.2);
  backdrop-filter: saturate(180%) blur(18px);
}

.playlist-background-popper .radar-background-submenu-panel {
  display: grid;
  gap: 2px;
  min-width: 168px;
}

.playlist-background-popper .radar-background-menu-item {
  justify-content: space-between;
}

.playlist-background-popper .radar-background-menu-arrow {
  margin-left: auto;
  color: var(--color-secondary);
  font-size: 18px;
  line-height: 1;
}

.playlist-background-popper .radar-background-menu-item.active {
  color: var(--color-text);
  background: var(--color-secondary-bg-for-transparent);
}

.playlist-background-popper .radar-background-menu-item.active::before {
  opacity: 1;
}

.aria-context-popper .item-info {
  display: flex;
  align-items: center;
  padding: 8px;
  color: var(--color-text);
  cursor: default;
}

.aria-context-popper .item-info img {
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  border-radius: 5px;
  object-fit: cover;
}

.aria-context-popper .item-info .info {
  min-width: 0;
  margin-left: 10px;
}

.aria-context-popper .item-info .title,
.aria-context-popper .item-info .subtitle {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 1;
}

.aria-context-popper .item-info .title {
  font-size: 14px;
  font-weight: 600;
}

.aria-context-popper .item-info .subtitle {
  color: var(--color-secondary);
  font-size: 12px;
}

.aria-context-popper hr {
  height: 1px;
  margin: 5px 8px;
  border: 0;
  background: var(--color-secondary-bg-for-transparent);
}
</style>
