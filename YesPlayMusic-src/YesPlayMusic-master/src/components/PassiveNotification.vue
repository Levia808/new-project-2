<template>
  <transition name="passive-notification">
    <div
      v-show="notification.show"
      class="passive-notification-layer"
      aria-live="polite"
      aria-atomic="true"
    >
      <div class="passive-notification-text">{{ notificationText }}</div>
    </div>
  </transition>
</template>

<script>
import { mapState } from 'vuex';

export default {
  name: 'PassiveNotification',
  computed: {
    ...mapState({
      notification: state => state.passiveNotification,
    }),
    notificationText() {
      return [this.notification.title, this.notification.body]
        .filter(Boolean)
        .join('  ');
    },
  },
};
</script>

<style scoped>
.passive-notification-layer {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%) scale(1);
  pointer-events: none;
  z-index: 1000;
}

.passive-notification-text {
  max-width: min(640px, calc(100vw - 48px));
  height: 40px;
  box-sizing: border-box;
  padding: 0 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(70, 70, 74, 0.72);
  color: rgba(255, 255, 255, 0.94);
  box-shadow: 0 14px 42px rgba(0, 0, 0, 0.22);
  backdrop-filter: blur(18px) saturate(140%);
  font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
    Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif;
  font-size: 14px;
  font-weight: 500;
  line-height: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.passive-notification-enter-active,
.passive-notification-leave-active {
  transition: opacity 260ms ease,
    transform 260ms cubic-bezier(0.22, 0.9, 0.25, 1);
}

.passive-notification-enter,
.passive-notification-leave-to {
  opacity: 0;
  transform: translate(-50%, calc(-50% + 10px)) scale(0.98);
}
</style>
