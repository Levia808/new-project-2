<template>
  <transition name="fade">
    <div v-show="toast.show" class="toast">{{ toast.text }}</div>
  </transition>
</template>

<script>
import { mapState } from 'vuex';

export default {
  name: 'Toast',
  computed: {
    ...mapState(['toast']),
  },
};
</script>

<style lang="scss" scoped>
.toast {
  position: fixed;
  bottom: 86px;
  left: 50%;
  transform: translate(-50%, 0);
  font-size: 13px;
  font-weight: 560;
  color: var(--color-text);
  background: var(--color-navbar-bg);
  box-shadow: var(--shadow-md);
  border: 1px solid var(--color-border-hairline);
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  border-radius: var(--radius-pill, 999px);
  box-sizing: border-box;
  padding: 8px 18px;
  z-index: 1010;
}

[data-theme='dark'] {
  .toast {
    background: var(--color-surface-elevated);
    border: 1px solid var(--color-border-subtle);
  }
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--motion-dur-icon, 160ms) var(--motion-ease-enter),
    transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
}
.fade-enter,
.fade-leave-to {
  opacity: 0;
  transform: translate(-50%, 8px);
}
</style>
