<template>
  <div ref="contextMenu" class="context-menu">
    <div
      v-if="showMenu"
      ref="menu"
      class="menu"
      tabindex="-1"
      :style="{ top: top, left: left }"
      @blur="deferCloseMenu"
      @click="closeMenu"
    >
      <slot></slot>
    </div>
  </div>
</template>

<script>
import { mapState } from 'vuex';

export default {
  name: 'ContextMenu',
  data() {
    return {
      showMenu: false,
      top: '0px',
      left: '0px',
    };
  },
  computed: {
    ...mapState(['player']),
  },
  methods: {
    setMenu(top, left) {
      let heightOffset = this.player.enabled ? 64 : 0;
      let largestHeight =
        window.innerHeight - this.$refs.menu.offsetHeight - heightOffset;
      let largestWidth = window.innerWidth - this.$refs.menu.offsetWidth - 25;
      if (top > largestHeight) top = largestHeight;
      if (left > largestWidth) left = largestWidth;
      this.top = top + 'px';
      this.left = left + 'px';
    },

    closeMenu() {
      this.showMenu = false;
      if (this.$parent.closeMenu !== undefined) {
        this.$parent.closeMenu();
      }
      this.$store.commit('enableScrolling', true);
    },
    deferCloseMenu() {
      window.setTimeout(() => {
        if (this.showMenu) this.closeMenu();
      }, 80);
    },

    openMenu(e) {
      this.showMenu = true;
      this.$nextTick(
        function () {
          this.$refs.menu.focus();
          this.setMenu(e.y, e.x);
        }.bind(this)
      );
      e.preventDefault();
      this.$store.commit('enableScrolling', false);
    },
  },
};
</script>

<style lang="scss" scoped>
.context-menu {
  width: 100%;
  height: 100%;
  user-select: none;
}

.menu {
  position: fixed;
  min-width: 176px;
  max-width: 264px;
  list-style: none;
  background: var(--color-navbar-bg);
  backdrop-filter: blur(22px) saturate(160%);
  -webkit-backdrop-filter: blur(22px) saturate(160%);
  box-shadow: var(--shadow-lg);
  border: 1px solid var(--color-border-hairline);
  border-radius: var(--radius-md, 12px);
  box-sizing: border-box;
  padding: 6px;
  z-index: 1000;
  -webkit-app-region: no-drag;
  transition: opacity var(--motion-dur-icon, 160ms) var(--motion-ease-enter),
    transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);

  &:focus {
    outline: none;
  }
}

[data-theme='dark'] {
  .menu {
    background: var(--color-surface-elevated);
    border-color: var(--color-border-subtle);
  }
}

@supports (-moz-appearance: none) {
  .menu {
    background-color: var(--color-surface) !important;
  }
}

.menu .item {
  position: relative;
  gap: 8px;
  font-weight: 560;
  font-size: 13px;
  padding: 8px 11px;
  border-radius: var(--radius-sm, 8px);
  cursor: default;
  color: var(--color-text);
  display: flex;
  align-items: center;
  transition: background var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease;

  &:hover,
  &:focus {
    color: var(--color-text);
    background: var(--color-surface-subtle);
    outline: none;
  }

  &:active {
    background: var(--color-surface-hover);
  }

  .svg-icon {
    height: 15px;
    width: 15px;
    color: var(--color-secondary);
    flex: 0 0 15px;
    margin-right: 0;
    transition: color var(--motion-dur-hover, 130ms) ease;
  }

  &:hover .svg-icon,
  &:focus .svg-icon {
    color: var(--color-primary);
  }
}

.menu ::v-deep(.codex-radar-background-action) {
  position: relative;
  gap: 8px;
  font-weight: 560;
  font-size: 13px;
  padding: 8px 11px;
  border-radius: var(--radius-sm, 8px);
  cursor: default;
  color: var(--color-text);
  display: flex;
  align-items: center;
  transition: background var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease;

  &:hover,
  &:focus {
    color: var(--color-text);
    background: var(--color-surface-subtle);
    outline: none;
  }
}

.menu ::v-deep(.radar-background-submenu) {
  position: relative;
}

.menu ::v-deep(.radar-background-submenu-panel) {
  position: absolute;
  top: -6px;
  left: calc(100% + 8px);
  display: none;
  min-width: 168px;
  padding: 6px;
  border: 1px solid var(--color-border-hairline);
  border-radius: var(--radius-md, 12px);
  background: var(--color-surface-elevated);
  box-shadow: var(--shadow-lg);
  box-sizing: border-box;
  z-index: 1001;
}

.menu ::v-deep(.radar-background-submenu-panel::before) {
  content: '';
  position: absolute;
  top: 0;
  right: 100%;
  width: 8px;
  height: 100%;
}

.menu ::v-deep(.radar-background-submenu:hover .radar-background-submenu-panel) {
  display: block;
}

.menu ::v-deep(.radar-background-menu-trigger) {
  justify-content: space-between;
}

.menu ::v-deep(.radar-background-menu-trigger::after) {
  content: '';
  width: 6px;
  height: 6px;
  margin-left: auto;
  border-top: 2px solid var(--color-secondary);
  border-right: 2px solid var(--color-secondary);
  transform: rotate(45deg);
}

.menu ::v-deep(.radar-background-submenu:hover .radar-background-menu-trigger) {
  color: var(--color-text);
  background: var(--color-surface-subtle);
}

hr {
  margin: 5px 8px;
  background: var(--color-border-hairline);
  height: 1px;
  box-shadow: none;
  border: none;
}

.item-info {
  padding: 8px 10px;
  display: flex;
  align-items: center;
  color: var(--color-text);
  cursor: default;
  img {
    height: 38px;
    width: 38px;
    border-radius: 6px;
    object-fit: cover;
  }
  .info {
    margin-left: 10px;
  }
  .title {
    font-size: 14px;
    font-weight: 640;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 1;
    overflow: hidden;
    word-break: break-all;
  }
  .subtitle {
    font-size: 12px;
    color: var(--color-secondary);
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 1;
    overflow: hidden;
    word-break: break-all;
  }
}
</style>
