<template>
  <el-dialog
    class="aria-modal-dialog"
    modal-class="aria-modal-overlay"
    :model-value="show"
    :title="title"
    :width="width"
    :style="modalStyles"
    :close-on-click-modal="clickOutsideHide"
    :close-on-press-escape="true"
    :lock-scroll="false"
    :align-center="true"
    :modal="true"
    :show-close="true"
    @update:model-value="handleVisibilityChange"
  >
    <div class="content"><slot></slot></div>
    <template v-if="showFooter" #footer>
      <div class="footer"><slot name="footer"></slot></div>
    </template>
  </el-dialog>
</template>

<script>
import { ElDialog } from 'element-plus';
import 'element-plus/es/components/dialog/style/css';

export default {
  name: 'Modal',
  components: { ElDialog },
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
      return { minWidth: this.minWidth };
    },
  },
  methods: {
    handleVisibilityChange(visible) {
      if (!visible && this.show) this.close();
    },
  },
};
</script>

<style lang="scss" scoped>
.content {
  overflow: auto;
  overflow-x: hidden;
  max-height: calc(100vh - 220px);
}

.footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  button {
    color: var(--color-text);
    background: var(--color-secondary-bg-for-transparent);
    border-radius: 8px;
    padding: 6px 16px;
    font-size: 14px;
    margin-left: 12px;
    transition: 0.2s;
    &:active {
      transform: scale(0.94);
    }
  }
  button.primary {
    color: var(--color-primary-bg);
    background: var(--color-primary-gradient);
    font-weight: 500;
  }
  button.block {
    width: 100%;
    margin-left: 0;
    &:active {
      transform: scale(0.98);
    }
  }
}
</style>

<style lang="scss">
.aria-modal-overlay {
  --el-bg-color: var(--color-body-bg);
  --el-text-color-primary: var(--color-text);
  --el-text-color-regular: var(--color-text);
  --el-border-color-lighter: var(--color-secondary-bg-for-transparent);
}

.aria-modal-overlay .aria-modal-dialog {
  --el-dialog-bg-color: var(--color-body-bg);
  --el-dialog-border-radius: 10px;
  --el-dialog-padding-primary: 22px;
  --el-dialog-box-shadow: 0 18px 54px rgba(0, 0, 0, 0.2);
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 64px);
  border: 1px solid var(--color-secondary-bg-for-transparent);
  color: var(--color-text);
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__header {
  flex: 0 0 auto;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--color-secondary-bg-for-transparent);
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__title {
  color: var(--color-text);
  font-size: 18px;
  font-weight: 600;
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__headerbtn {
  width: 34px;
  height: 34px;
  border-radius: 50%;
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__headerbtn:hover {
  background: var(--color-secondary-bg-for-transparent);
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__body {
  min-height: 0;
  overflow: hidden;
  padding: 16px 0 0;
  color: var(--color-text);
}

.aria-modal-overlay .aria-modal-dialog .el-dialog__footer {
  flex: 0 0 auto;
  padding: 16px 0 0;
  border-top: 1px solid var(--color-secondary-bg-for-transparent);
}
</style>
