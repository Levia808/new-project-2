<template>
  <div class="linux-titlebar">
    <div class="logo">
      <img src="img/logos/yesplaymusic-white24x24.png" />
    </div>
    <div class="title">{{ title }}</div>
    <div class="controls">
      <button class="button minimize" type="button" @click="windowMinimize">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M5 12h14" />
        </svg>
      </button>
      <button
        class="button max-restore"
        type="button"
        @click="windowMaxRestore"
      >
        <svg v-if="isMaximized" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M8 8h8v8H8z" />
          <path d="M10 6h8v8" />
        </svg>
        <svg v-else viewBox="0 0 24 24" aria-hidden="true">
          <path d="M7 7h10v10H7z" />
        </svg>
      </button>
      <button class="button close" type="button" @click="windowClose">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="m7 7 10 10M17 7 7 17" />
        </svg>
      </button>
    </div>
  </div>
</template>

<script>
// icons by https://github.com/microsoft/vscode-codicons
import 'vscode-codicons/dist/codicon.css';

import { mapState } from 'vuex';

import { desktop } from '@/electron/desktopBridge';

export default {
  name: 'LinuxTitlebar',
  data() {
    return {
      isMaximized: false,
    };
  },
  computed: {
    ...mapState(['title']),
  },
  created() {
    this._stopWindowSubscription = desktop?.onMaximized(value => {
      this.isMaximized = value;
    });
  },
  beforeDestroy() {
    this._stopWindowSubscription?.();
  },
  methods: {
    windowMinimize() {
      desktop?.minimize();
    },
    windowMaxRestore() {
      desktop?.toggleMaximize();
    },
    windowClose() {
      desktop?.close();
    },
  },
};
</script>

<style lang="scss" scoped>
.linux-titlebar {
  --titlebar-control-scale: 1.2;
  position: fixed;
  top: calc(8px * var(--titlebar-control-scale));
  right: 14px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  height: calc(28px * var(--titlebar-control-scale));
  padding: 0;
  z-index: 240;
  -webkit-app-region: no-drag;
  background: transparent;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  border-bottom: 0;

  .logo {
    padding: 0 8px;
  }

  .title {
    padding: 8px 0 8px 4px;
    font-size: 12px;
    font-family: 'Segoe UI', 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;
    margin-right: auto;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: calc(6px * var(--titlebar-control-scale));
    -webkit-app-region: no-drag;
    .button {
      width: calc(32px * var(--titlebar-control-scale));
      height: calc(28px * var(--titlebar-control-scale));
      display: flex;
      justify-content: center;
      align-items: center;
      border: 0;
      border-radius: var(--radius-xs, 6px);
      background: transparent;
      box-shadow: none;
      color: var(--color-secondary);
      transition: transform var(--motion-dur-hover, 130ms) ease,
        color var(--motion-dur-hover, 130ms) ease,
        background var(--motion-dur-hover, 130ms) ease;
      cursor: pointer;
      -webkit-app-region: no-drag;
      svg {
        width: calc(12px * var(--titlebar-control-scale));
        height: calc(12px * var(--titlebar-control-scale));
        fill: none;
        stroke: currentColor;
        stroke-width: calc(1.75px * var(--titlebar-control-scale));
        stroke-linecap: round;
        stroke-linejoin: round;
      }
      &:hover {
        background: var(--color-secondary-bg-for-transparent);
        box-shadow: none;
        color: var(--color-text);
      }
      &:active {
        transform: scale(0.95);
        background: transparent;
      }
      &.close {
        &:hover {
          background: rgba(233, 78, 98, 0.14);
          color: var(--color-primary, #E94E62);
        }
        &:active {
          background: rgba(233, 78, 98, 0.22);
        }
      }
      &.minimize {
        svg {
          transform: translateY(1px);
        }
      }
      &.max-restore {
        svg {
          transform: translateY(0.5px);
        }
      }
    }
  }
}
</style>
