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
  min-width: 168px;
  max-width: 260px;
  list-style: none;
  background: #0d1117;
  box-shadow: 0 18px 52px rgba(0, 0, 0, 0.26);
  border: 1px solid rgba(125, 133, 144, 0.16);
  border-radius: 8px;
  box-sizing: border-box;
  padding: 6px;
  z-index: 1000;
  -webkit-app-region: no-drag;
  transition: opacity 160ms ease-out, transform 160ms ease-out;

  &:focus {
    outline: none;
  }
}

[data-theme='dark'] {
  .menu {
    background: #0d1117;
    border-color: rgba(125, 133, 144, 0.16);
    box-shadow: 0 18px 52px rgba(0, 0, 0, 0.34);
  }
  .menu .item:hover {
    color: #ffffff;
  }
}

@supports (-moz-appearance: none) {
  .menu {
    background-color: #0d1117 !important;
  }
}

.menu .item {
  position: relative;
  gap: 8px;
  font-weight: 600;
  font-size: 14px;
  padding: 10px 12px;
  border-radius: 6px;
  cursor: default;
  color: #ffffff;
  display: flex;
  align-items: center;
  transition: background 180ms ease, color 180ms ease, filter 300ms ease,
    transform 300ms ease;

  &:hover,
  &:focus {
    color: #ffffff;
    background: #21262c;
    outline: none;
  }

  &:active,
  &:focus {
    background: #1a1f24;
  }

  &::before {
    content: '';
    position: absolute;
    top: 5px;
    bottom: 5px;
    left: -6px;
    width: 4px;
    border-radius: 5px;
    background: #2f81f7;
    opacity: 0;
    transition: opacity 180ms ease;
  }

  &:hover::before,
  &:focus::before,
  &:active::before {
    opacity: 1;
  }

  .svg-icon {
    height: 15px;
    width: 15px;
    color: #7d8590;
    flex: 0 0 15px;
    margin-right: 0;
    transition: color 180ms ease;
  }

  &:hover .svg-icon,
  &:focus .svg-icon,
  &:active .svg-icon {
    color: #c9d1d9;
  }
}

.menu:hover .item:not(:hover) {
  filter: blur(1px);
  transform: scale(0.96);
}

hr {
  margin: 6px 10px;
  background: rgba(125, 133, 144, 0.18);
  height: 1px;
  box-shadow: none;
  border: none;
}

.item-info {
  padding: 10px 10px;
  display: flex;
  align-items: center;
  color: #ffffff;
  cursor: default;
  img {
    height: 38px;
    width: 38px;
    border-radius: 6px;
  }
  .info {
    margin-left: 10px;
  }
  .title {
    font-size: 16px;
    font-weight: 600;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 1;
    overflow: hidden;
    word-break: break-all;
  }
  .subtitle {
    font-size: 12px;
    color: #7d8590;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 1;
    overflow: hidden;
    word-break: break-all;
  }
}
</style>
