<template>
  <div>
    <nav>
      <div class="navigation-buttons">
        <button-icon @click.native="go('back')"
          ><svg-icon icon-class="arrow-left"
        /></button-icon>
        <button-icon @click.native="go('forward')"
          ><svg-icon icon-class="arrow-right"
        /></button-icon>
      </div>
      <div class="navigation-links" :style="navSliderStyle" aria-label="主导航">
        <router-link
          v-for="(item, index) in navItems"
          :key="item.to"
          :to="item.to"
          :class="{ active: activeNavIndex === index }"
          >{{ item.label }}</router-link
        >
        <div class="liquid-slider" aria-hidden="true"></div>
      </div>
      <div class="right-part">
        <img
          class="avatar"
          :src="avatarUrl"
          loading="lazy"
          @click="showUserProfileMenu"
        />
      </div>
    </nav>

    <ContextMenu ref="userProfileMenu">
      <div class="item" @click="toSettings">
        <svg-icon icon-class="settings" />
        {{ $t('library.userProfileMenu.settings') }}
      </div>
      <div v-if="!isLooseLoggedIn" class="item" @click="toLogin">
        <svg-icon icon-class="login" />
        {{ $t('login.login') }}
      </div>
      <div v-if="isLooseLoggedIn" class="item" @click="logout">
        <svg-icon icon-class="logout" />
        {{ $t('library.userProfileMenu.logout') }}
      </div>
      <hr />
      <div class="item" @click="toAbout">
        <svg-icon icon-class="about" />
        {{ $t('library.userProfileMenu.about') }}
      </div>
    </ContextMenu>
  </div>
</template>

<script>
import { mapState } from 'vuex';
import { isLooseLoggedIn, doLogout } from '@/utils/auth';

// import icons for win32 title bar
// icons by https://github.com/microsoft/vscode-codicons
import 'vscode-codicons/dist/codicon.css';

import ContextMenu from '@/components/ContextMenu.vue';
import ButtonIcon from '@/components/ButtonIcon.vue';

export default {
  name: 'Navbar',
  components: {
    ButtonIcon,
    ContextMenu,
  },
  data() {
    return {
      langs: ['zh-CN', 'zh-TW', 'en', 'tr'],
    };
  },
  computed: {
    ...mapState(['settings', 'data']),
    isLooseLoggedIn() {
      return isLooseLoggedIn();
    },
    neteaseUrlLoginProfile() {
      try {
        return JSON.parse(localStorage.getItem('neteaseUrlLoginProfile')) || {};
      } catch {
        return {};
      }
    },
    avatarUrl() {
      if (
        this.isLooseLoggedIn &&
        this.neteaseUrlLoginProfile?.avatarUrl &&
        !this.data?.user?.avatarUrl
      ) {
        return `${this.neteaseUrlLoginProfile.avatarUrl}?param=512y512`;
      }
      return this.data?.user?.avatarUrl && this.isLooseLoggedIn
        ? `${this.data?.user?.avatarUrl}?param=512y512`
        : 'http://s4.music.126.net/style/web2/img/default/default_avatar.jpg?param=60y60';
    },
    navItems() {
      return [
        { to: '/', label: this.$t('nav.home'), routeNames: ['home'] },
        {
          to: '/explore',
          label: this.$t('nav.explore'),
          routeNames: ['explore'],
        },
        {
          to: '/search',
          label: this.$t('nav.search'),
          routeNames: ['search', 'searchType'],
        },
        { to: '/downloads', label: '下载', routeNames: ['downloads'] },
        {
          to: '/library',
          label: this.$t('nav.library'),
          routeNames: ['library', 'likedSongs'],
        },
      ];
    },
    activeNavIndex() {
      return this.navItems.findIndex(item =>
        item.routeNames.includes(this.$route.name)
      );
    },
    navSliderStyle() {
      const activeIndex = Math.max(this.activeNavIndex, 0);
      return {
        '--nav-count': this.navItems.length,
        '--active-index': activeIndex,
        '--slider-opacity': this.activeNavIndex < 0 ? 0 : 1,
      };
    },
  },
  methods: {
    go(where) {
      if (where === 'back') this.$router.go(-1);
      else this.$router.go(1);
    },
    showUserProfileMenu(e) {
      this.$refs.userProfileMenu.openMenu(e);
    },
    logout() {
      if (!confirm('确定要退出登录吗？')) return;
      doLogout();
      this.$router.push({ name: 'home' });
    },
    toSettings() {
      this.$router.push({ name: 'settings' });
    },
    toAccountSettings() {
      this.$router.push({ name: 'settings', query: { panel: 'account' } });
    },
    toAbout() {
      this.$router.push({ name: 'about' });
    },
    toLogin() {
      this.toAccountSettings();
    },
  },
};
</script>

<style lang="scss" scoped>
nav {
  position: fixed;
  top: 28px;
  right: 0;
  left: 0;
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr) 120px;
  align-items: center;
  height: 56px;
  padding: {
    right: 10vw;
    left: 10vw;
  }
  background: transparent;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  border-bottom: 0;
  box-shadow: none;
  z-index: 100;
  -webkit-app-region: drag;
}

@media (max-width: 1336px) {
  nav {
    padding: 0 max(5vw, 90px);
  }
}

@supports (-moz-appearance: none) {
  nav {
    background: transparent;
  }
}

nav.has-custom-titlebar {
  padding-top: 0;
}

.navigation-buttons {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  .svg-icon {
    height: 24px;
    width: 24px;
  }
  button {
    -webkit-app-region: no-drag;
  }
}
@media (max-width: 970px) {
  .navigation-buttons {
    width: auto;
  }
}

.navigation-links {
  --gap: 6px;
  --radius: 16px;
  --speed: 0.55s;
  --ease: cubic-bezier(0.22, 0.9, 0.25, 1);

  grid-column: 2;
  justify-self: center;
  position: relative;
  display: inline-grid;
  grid-template-columns: repeat(var(--nav-count), minmax(0, 1fr));
  justify-content: center;
  width: min(520px, calc(100vw - 420px));
  min-width: 360px;
  padding: var(--gap);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: var(--radius);
  background: rgba(0, 0, 0, 0.38);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05),
    0 10px 26px rgba(0, 0, 0, 0.16);
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  overflow: hidden;
  user-select: none;
  a {
    position: relative;
    z-index: 2;
    -webkit-app-region: no-drag;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 40px;
    padding: 0 28px;
    font-size: 13px;
    font-weight: 500;
    letter-spacing: 0.5px;
    text-decoration: none;
    color: rgba(255, 255, 255, 0.34);
    border-radius: calc(var(--radius) - 4px);
    transition: color 0.35s ease, transform 0.2s ease;
    -webkit-user-drag: none;
    white-space: nowrap;
    &:hover {
      color: rgba(255, 255, 255, 0.78);
      text-decoration: none;
    }
    &:active {
      transform: scale(0.97);
    }
  }
  a.active {
    color: #fff;
  }
}

.search {
  .svg-icon {
    height: 18px;
    width: 18px;
  }
}

.right-part {
  grid-column: 3;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  .avatar {
    user-select: none;
    height: 30px;
    margin-left: 12px;
    vertical-align: -7px;
    border-radius: 50%;
    cursor: pointer;
    -webkit-app-region: no-drag;
    -webkit-user-drag: none;
    &:hover {
      filter: brightness(80%);
    }
  }
  .search-button {
    display: none;
    -webkit-app-region: no-drag;
  }
}
</style>

<style lang="scss">
.win32-titlebar,
.linux-titlebar {
  position: fixed;
  top: 8px;
  right: 14px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  height: 28px;
  padding: 0;
  z-index: 240;
  -webkit-app-region: no-drag;
  background: transparent;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  border-bottom: 0;
}

.win32-titlebar .controls,
.linux-titlebar .controls {
  display: flex;
  align-items: center;
  gap: 6px;
  -webkit-app-region: no-drag;
}

.win32-titlebar .controls .button,
.linux-titlebar .controls .button {
  width: 32px;
  height: 28px;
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
}

.win32-titlebar .controls .button svg,
.linux-titlebar .controls .button svg {
  width: 12px;
  height: 12px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.75;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.win32-titlebar .controls .button:hover,
.linux-titlebar .controls .button:hover {
  transform: translateY(-2px);
  background: transparent;
  box-shadow: none;
  color: rgba(255, 255, 255, 0.98);
}

.win32-titlebar .controls .button:active,
.linux-titlebar .controls .button:active {
  transform: translateY(0);
  background: transparent;
}

.win32-titlebar .controls .button.close:hover,
.linux-titlebar .controls .button.close:hover {
  background: transparent;
  color: rgba(255, 92, 92, 0.98);
}

.win32-titlebar .controls .button.close:active,
.linux-titlebar .controls .button.close:active {
  background: transparent;
}

.win32-titlebar .controls .button.minimize svg,
.linux-titlebar .controls .button.minimize svg {
  transform: translateY(1px);
}

.win32-titlebar .controls .button.max-restore svg,
.linux-titlebar .controls .button.max-restore svg {
  transform: translateY(0.5px);
}

.navigation-links .liquid-slider {
  position: absolute;
  top: var(--gap);
  bottom: var(--gap);
  left: var(--gap);
  width: calc((100% - 2 * var(--gap)) / var(--nav-count));
  border-radius: calc(var(--radius) - 4px);
  background: #222;
  z-index: 1;
  opacity: var(--slider-opacity);
  transform: translateX(calc(var(--active-index) * 100%));
  transition: transform var(--speed) var(--ease), background 0.3s ease,
    opacity 0.3s ease;
}

.navigation-links .liquid-slider::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.06),
    inset 0 -1px 2px rgba(0, 0, 0, 0.6);
}
</style>
