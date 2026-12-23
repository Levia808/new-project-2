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

function getIpcRenderer() {
  if (typeof window === 'undefined' || typeof window.require !== 'function') {
    return null;
  }
  try {
    return window.require('electron').ipcRenderer;
  } catch {
    return null;
  }
}

const ipcRenderer = getIpcRenderer();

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
    if (ipcRenderer) {
      ipcRenderer.on('isMaximized', (_, value) => {
        this.isMaximized = value;
      });
    }
  },
  methods: {
    windowMinimize() {
      if (!ipcRenderer) return;
      ipcRenderer.send('minimize');
    },
    windowMaxRestore() {
      if (!ipcRenderer) return;
      ipcRenderer.send('maximizeOrUnmaximize');
    },
    windowClose() {
      if (!ipcRenderer) return;
      ipcRenderer.send('close');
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
      border-radius: 0;
      background: transparent;
      box-shadow: none;
      color: rgba(255, 255, 255, 0.86);
      transition: transform 0.18s ease, color 0.18s ease, opacity 0.18s ease;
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
        transform: translateY(calc(-2px * var(--titlebar-control-scale)));
        background: transparent;
        box-shadow: none;
        color: rgba(255, 255, 255, 0.98);
      }
      &:active {
        transform: translateY(0);
        background: transparent;
      }
      &.close {
        &:hover {
          background: transparent;
          color: rgba(255, 92, 92, 0.98);
        }
        &:active {
          background: transparent;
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
