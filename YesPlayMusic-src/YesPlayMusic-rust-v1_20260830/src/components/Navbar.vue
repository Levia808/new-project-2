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
      <el-segmented
        class="navigation-links"
        :model-value="activeNavValue"
        :options="navSegmentOptions"
        aria-label="主导航"
        @change="navigateToSection"
      />
      <div class="right-part">
        <el-dropdown
          trigger="click"
          popper-class="profile-dropdown-popper"
          @command="handleUserMenuCommand"
        >
          <button class="avatar-trigger" type="button" aria-label="用户菜单">
            <img class="avatar" :src="avatarUrl" loading="lazy" />
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="settings">
                <svg-icon icon-class="settings" />
                {{ $t('library.userProfileMenu.settings') }}
              </el-dropdown-item>
              <el-dropdown-item v-if="!isLooseLoggedIn" command="login">
                <svg-icon icon-class="login" />
                {{ $t('login.login') }}
              </el-dropdown-item>
              <el-dropdown-item v-if="isLooseLoggedIn" command="logout">
                <svg-icon icon-class="logout" />
                {{ $t('library.userProfileMenu.logout') }}
              </el-dropdown-item>
              <el-dropdown-item command="about" divided>
                <svg-icon icon-class="about" />
                {{ $t('library.userProfileMenu.about') }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </nav>
  </div>
</template>

<script>
import { mapState } from 'vuex';
import { isLooseLoggedIn, doLogout } from '@/utils/auth';

// import icons for win32 title bar
// icons by https://github.com/microsoft/vscode-codicons
import 'vscode-codicons/dist/codicon.css';

import {
  ElDropdown,
  ElDropdownItem,
  ElDropdownMenu,
  ElSegmented,
} from 'element-plus';
import 'element-plus/es/components/dropdown/style/css';
import 'element-plus/es/components/segmented/style/css';
import ButtonIcon from '@/components/ButtonIcon.vue';

export default {
  name: 'Navbar',
  components: {
    ButtonIcon,
    ElDropdown,
    ElDropdownItem,
    ElDropdownMenu,
    ElSegmented,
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
    navSegmentOptions() {
      return this.navItems.map(({ to, label }) => ({ value: to, label }));
    },
    activeNavValue() {
      const activeItem = this.navItems.find(item =>
        item.routeNames.includes(this.$route.name)
      );
      return activeItem?.to;
    },
  },
  methods: {
    go(where) {
      if (where === 'back') this.$router.go(-1);
      else this.$router.go(1);
    },
    navigateToSection(path) {
      if (path && path !== this.$route.path) this.$router.push(path);
    },
    handleUserMenuCommand(command) {
      if (command === 'settings') this.toSettings();
      if (command === 'login') this.toLogin();
      if (command === 'logout') this.logout();
      if (command === 'about') this.toAbout();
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
  --el-segmented-bg-color: var(--color-secondary-bg-for-transparent);
  --el-segmented-color: var(--color-secondary);
  --el-segmented-padding: 4px;
  --el-segmented-item-selected-color: var(--color-text);
  --el-segmented-item-selected-bg-color: var(--color-body-bg);
  --el-segmented-item-hover-color: var(--color-text);
  --el-segmented-item-hover-bg-color: transparent;
  --el-segmented-item-active-bg-color: var(--color-secondary-bg-for-transparent);
  --el-border-radius-base: 12px;
  grid-column: 2;
  justify-self: center;
  width: min(520px, calc(100vw - 420px));
  min-width: min(320px, calc(100vw - 240px));
  min-height: 44px;
  border: 1px solid var(--color-secondary-bg-for-transparent);
  border-radius: 12px;
  background: rgba(128, 128, 128, 0.1);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  backdrop-filter: blur(14px) saturate(145%);
  -webkit-backdrop-filter: blur(14px) saturate(145%);
  -webkit-app-region: no-drag;
}

.navigation-links :deep(.el-segmented__item) {
  justify-content: center;
  min-height: 34px;
  white-space: nowrap;
  -webkit-app-region: no-drag;
  transition: color 160ms ease, background-color 160ms ease;
}

.navigation-links :deep(.el-segmented__item-label) {
  padding: 0 8px;
  font-size: 13px;
  font-weight: 500;
}

.navigation-links :deep(.el-segmented__item-selected) {
  z-index: 1;
  border-radius: 9px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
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
    width: 30px;
    vertical-align: -7px;
    border-radius: 50%;
    -webkit-app-region: no-drag;
    -webkit-user-drag: none;
  }
  .avatar-trigger {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 38px;
    height: 38px;
    padding: 4px;
    border-radius: 50%;
    -webkit-app-region: no-drag;
    transition: background-color 160ms ease, transform 160ms ease;

    &:hover {
      background: var(--color-secondary-bg-for-transparent);
    }

    &:active {
      transform: scale(0.95);
    }

    &:focus-visible {
      outline: 2px solid var(--color-primary);
      outline-offset: 2px;
    }
  }
  .search-button {
    display: none;
    -webkit-app-region: no-drag;
  }
}
</style>

<style lang="scss">
.profile-dropdown-popper.el-popper {
  --el-bg-color-overlay: var(--color-body-bg);
  --el-text-color-regular: var(--color-text);
  --el-border-color-light: var(--color-secondary-bg-for-transparent);
  --el-dropdown-menuItem-hover-fill: var(--color-secondary-bg-for-transparent);
  --el-dropdown-menuItem-hover-color: var(--color-text);
  border-radius: 8px;
}

.profile-dropdown-popper .el-dropdown-menu {
  padding: 4px;
  border-radius: 8px;
}

.profile-dropdown-popper .el-dropdown-menu__item {
  gap: 9px;
  margin: 1px 0;
  border-radius: 5px;
  padding: 8px 10px;
}

.profile-dropdown-popper .el-dropdown-menu__item .svg-icon {
  width: 15px;
  height: 15px;
  color: var(--color-secondary);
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
