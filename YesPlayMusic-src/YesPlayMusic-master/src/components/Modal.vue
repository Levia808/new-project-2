<template>
  <div v-show="show" class="shade" @click="clickOutside">
    <div class="modal" :style="modalStyles" @click.stop>
      <div class="header">
        <div class="title">{{ title }}</div>
        <button class="close" @click="close"
          ><svg-icon icon-class="x"
        /></button>
      </div>
      <div class="content"><slot></slot></div>
      <div v-if="showFooter" class="footer">
        <!-- <button>取消</button>
        <button class="primary">确定</button> -->
        <slot name="footer"></slot>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'Modal',
  props: {
    show: Boolean,
    close: Function,
    title: {
      type: String,
      default: 'Title',
    },
    showFooter: {
      type: Boolean,
      default: true,
    },
    width: {
      type: String,
      default: '50vw',
    },
    clickOutsideHide: {
      type: Boolean,
      default: false,
    },
    minWidth: {
      type: String,
      default: 'calc(min(23rem, 100vw))',
    },
  },
  computed: {
    modalStyles() {
      return {
        width: this.width,
        minWidth: this.minWidth,
      };
    },
  },
  methods: {
    clickOutside() {
      if (this.clickOutsideHide) {
        this.close();
      }
    },
  },
};
</script>

<style lang="scss" scoped>
.shade {
  background: rgba(20, 20, 28, 0.36);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  right: 0;
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal {
  background: var(--color-surface);
  box-shadow: var(--shadow-lg);
  border: 1px solid var(--color-border-hairline);
  padding: 22px 0;
  border-radius: var(--radius-lg, 16px);
  width: 50vw;
  margin: auto 0;
  font-size: 14px;
  color: var(--color-text);
  z-index: 100;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 128px - 64px);

  ::-webkit-scrollbar {
    width: 4px;
  }
  ::-webkit-scrollbar-track {
    background: transparent;
    border: unset;
    width: 0;
  }
  ::-webkit-scrollbar-thumb {
    background: var(--color-secondary-bg-for-transparent);
  }
}

@supports (-moz-appearance: none) {
  .modal {
    background: var(--color-surface) !important;
  }
}

.content {
  overflow: auto;
  overflow-x: hidden;
  padding: 0 24px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 0 24px 20px 24px;
  .title {
    font-weight: 700;
    font-size: 18px;
    letter-spacing: -0.02em;
  }
  button {
    color: var(--color-secondary);
    border-radius: 50%;
    height: 32px;
    width: 32px;
    display: flex;
    justify-content: center;
    align-items: center;
    transition: background var(--motion-dur-hover, 130ms) ease,
      color var(--motion-dur-hover, 130ms) ease;
    &:hover {
      color: var(--color-text);
      background: var(--color-surface-subtle);
    }
  }
  .svg-icon {
    height: 16px;
    width: 16px;
  }
}

.footer {
  padding-top: 16px;
  margin: 16px 24px 24px 24px;
  border-top: 1px solid var(--color-border-hairline);
  display: flex;
  justify-content: flex-end;
  margin-bottom: -8px;
  button {
    color: var(--color-text);
    background: var(--color-surface-subtle);
    border-radius: var(--radius-sm, 8px);
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 600;
    margin-left: 10px;
    transition: transform var(--motion-dur-hover, 130ms) ease,
      background var(--motion-dur-hover, 130ms) ease;
    &:hover {
      background: var(--color-surface-hover);
    }
    &:active {
      transform: scale(0.96);
    }
  }
  button.primary {
    color: #ffffff;
    background: var(--color-primary);
    font-weight: 600;
    &:hover {
      background: var(--color-primary-hover);
    }
  }
  button.block {
    width: 100%;
    margin-left: 0;
    &:active {
      transform: scale(0.98);
    }
  }
}

[data-theme='dark'] {
  .shade {
    background: rgba(8, 7, 12, 0.56);
    color: var(--color-text);
  }

  .modal {
    background: var(--color-surface-elevated);
    border: 1px solid var(--color-border-subtle);
  }
}
</style>
