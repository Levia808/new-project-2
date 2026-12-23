<template>
  <div class="login">
    <div class="section-1">
      <img src="/img/logos/yesplaymusic.png" />
      <svg-icon icon-class="x"></svg-icon>
      <img src="/img/logos/netease-music.png" />
    </div>
    <div class="section-2">
      <div
        class="card"
        @mouseover="activeCard = 1"
        @mouseleave="activeCard = 0"
        @click="goTo('account')"
      >
        <div class="container" :class="{ active: activeCard === 1 }">
          <div class="title-info">
            <div class="title">{{ $t('login.loginText') }}</div>
            <div class="info">{{ $t('login.accessToAll') }}</div>
          </div>
          <svg-icon icon-class="arrow-right"></svg-icon>
        </div>
      </div>
      <div
        class="card"
        @mouseover="activeCard = 2"
        @mouseleave="activeCard = 0"
        @click="goTo('username')"
      >
        <div class="container" :class="{ active: activeCard === 2 }">
          <div class="title-info">
            <div class="title">{{ $t('login.search') }}</div>
            <div class="info">{{ $t('login.readonly') }}</div>
          </div>
          <svg-icon icon-class="arrow-right"></svg-icon>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import NProgress from 'nprogress';

import SvgIcon from '@/components/SvgIcon.vue';

export default {
  name: 'Login',
  components: {
    SvgIcon,
  },
  data() {
    return {
      activeCard: 0,
    };
  },
  created() {
    NProgress.done();
  },
  methods: {
    goTo(path) {
      this.$router.push({ path: '/login/' + path });
    },
  },
};
</script>

<style lang="scss" scoped>
.login {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: calc(100vh - 192px);
}

.section-1 {
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  img {
    height: 64px;
    margin: 20px;
  }
  .svg-icon {
    height: 24px;
    width: 24px;
    color: rgba(82, 82, 82, 0.28);
  }
}

.section-2 {
  display: flex;
  align-items: center;
  flex-direction: column;
}
.card {
  cursor: pointer;
  margin-top: 14px;
  margin-bottom: 14px;
  display: flex;
  justify-content: center;
  align-items: center;
  background: var(--color-surface);
  border: 1px solid var(--color-border-hairline);
  box-shadow: var(--shadow-sm);
  border-radius: var(--radius-lg, 16px);
  height: 120px;
  width: 320px;
  transition: transform var(--motion-dur-hover, 130ms) var(--motion-ease-enter),
    border-color var(--motion-dur-hover, 130ms) ease,
    box-shadow var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease;
  padding: 0 22px;
  box-sizing: border-box;

  &:hover {
    transform: translateY(-2px);
    border-color: var(--color-border-focus);
    box-shadow: var(--shadow-md);
    background: var(--color-primary-bg);
  }

  .active {
    .title-info {
      transform: translateX(-6px);
    }
    .svg-icon {
      opacity: 1;
      visibility: visible;
      transform: translateX(6px);
    }
  }

  .container {
    display: flex;
    align-items: center;
    color: var(--color-primary);
  }

  .title-info {
    transition: transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
  }

  .title {
    font-size: 20px;
    font-weight: 700;
  }
  .info {
    margin-top: 4px;
    font-size: 13px;
    color: var(--color-secondary);
  }
  .svg-icon {
    opacity: 0;
    height: 20px;
    width: 20px;
    margin-left: 16px;
    transition: opacity var(--motion-dur-icon, 160ms) ease,
      transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
  }
}
</style>
