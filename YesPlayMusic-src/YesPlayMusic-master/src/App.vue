<template>
  <div
    id="app"
    :class="{
      'user-select-none': userSelectNone,
      'compact-navbar': isWindowsPlatform,
      'library-route': isLibraryRoute,
      'now-playing-active': showLyrics,
    }"
  >
    <Scrollbar v-show="!showLyrics" ref="scrollbar" />
    <div
      v-show="showNavbar && showWin32Titlebar"
      class="window-drag-bar"
      aria-hidden="true"
    ></div>
    <Navbar v-show="showNavbar" ref="navbar" />
    <Win32Titlebar v-show="showNavbar && showWin32Titlebar" />
    <main
      ref="main"
      :class="{ 'page-layer-motion': pageLayeredMotionEnabled }"
      :style="mainStyle"
      @scroll="handleScroll"
    >
      <transition
        :name="pageTransitionName"
        :css="pageMotionEnabled"
        :duration="pageTransitionDuration"
        mode="out-in"
        appear
        @leave="handlePageLeave"
      >
        <keep-alive :max="8">
          <router-view
            v-if="$route.meta.keepAlive"
            :key="$route.fullPath"
          ></router-view>
        </keep-alive>
      </transition>
      <transition
        :name="pageTransitionName"
        :css="pageMotionEnabled"
        :duration="pageTransitionDuration"
        mode="out-in"
        appear
        @leave="handlePageLeave"
      >
        <router-view
          v-if="!$route.meta.keepAlive"
          :key="$route.fullPath"
        ></router-view>
      </transition>
    </main>
    <transition name="slide-up">
      <Player v-if="enablePlayer" v-show="showPlayer" ref="player" />
    </transition>
    <Toast />
    <PassiveNotification />
    <ModalAddTrackToPlaylist v-if="isAccountLoggedIn" />
    <ModalNewPlaylist v-if="isAccountLoggedIn" />
    <transition v-if="enablePlayer" name="slide-up" mode="out-in">
      <LegacyLyrics v-if="showLyrics && settings.legacyNowPlaying" key="legacy" />
      <AppleNowPlaying v-else-if="showLyrics" key="apple-now-playing" />
    </transition>
    <div v-if="isAboutPage" class="about-overlay">
      <router-view :key="$route.fullPath" />
    </div>
  </div>
</template>

<script>
import ModalAddTrackToPlaylist from './components/ModalAddTrackToPlaylist.vue';
import ModalNewPlaylist from './components/ModalNewPlaylist.vue';
import Scrollbar from './components/Scrollbar.vue';
import Navbar from './components/Navbar.vue';
import Win32Titlebar from './components/Win32Titlebar.vue';
import Player from './components/Player.vue';
import Toast from './components/Toast.vue';
import PassiveNotification from './components/PassiveNotification.vue';
import { subscribeDesktopControls } from './electron/ipcRenderer';
import { desktop } from './electron/desktopBridge';
import {
  isAccountLoggedIn,
  isLooseLoggedIn,
  isLoggedIn,
  restorePersistedLoginState,
} from '@/utils/auth';
import { mapState } from 'vuex';

export default {
  name: 'App',
  components: {
    Navbar,
    Player,
    Toast,
    ModalAddTrackToPlaylist,
    ModalNewPlaylist,
    AppleNowPlaying: () => import(/* webpackChunkName: "aria-now-playing" */ './views/appleNowPlaying/NowPlaying.vue'),
    LegacyLyrics: () => import(/* webpackChunkName: "aria-legacy-player" */ './views/lyrics.vue'),
    Scrollbar,
    PassiveNotification,
    Win32Titlebar,
  },
  data() {
    return {
      isElectron: process.env.IS_ELECTRON, // true || undefined
      userSelectNone: false,
      mainScrollPositions: {},
      restoreMainScrollTimer: null,
    };
  },
  watch: {
    '$route.fullPath'(to, from) {
      this.saveMainScrollPosition(from);
      this.restoreMainScrollPosition(to);
      if (this.showLyrics) this.$store.commit('toggleLyrics');
    },
  },
  computed: {
    ...mapState(['showLyrics', 'settings', 'player', 'enableScrolling']),
    isWindowsPlatform() {
      return desktop?.platform === 'win32';
    },
    isAboutPage() {
      return this.$route.name === 'about';
    },
    isLibraryRoute() {
      return this.$route.name === 'library';
    },
    pageMotionEnabled() {
      return this.settings?.pageMotionEnabled !== false;
    },
    pageLayeredMotionEnabled() {
      return (
        this.pageMotionEnabled &&
        this.settings?.pageLayeredMotionEnabled !== false
      );
    },
    scrollLayerMotionEnabled() {
      return (
        this.pageMotionEnabled &&
        this.settings?.scrollLayerMotionEnabled !== false
      );
    },
    scrollLayerMotionThreshold() {
      const value = Number(this.settings?.scrollLayerMotionThreshold);
      if (!Number.isFinite(value)) return 1.6;
      return Math.min(4, Math.max(0.8, value));
    },
    scrollLayerMotionDistance() {
      const value = Number(this.settings?.scrollLayerMotionDistance);
      if (!Number.isFinite(value)) return 16;
      return Math.min(28, Math.max(8, value));
    },
    pageTransitionDuration() {
      const value = Number(this.settings?.pageMotionDuration);
      if (!Number.isFinite(value)) return 280;
      return Math.min(700, Math.max(120, value));
    },
    pageTransitionDistance() {
      const value = Number(this.settings?.pageMotionDistance);
      if (!Number.isFinite(value)) return 18;
      return Math.min(42, Math.max(4, value));
    },
    pageTransitionScale() {
      const value = Number(this.settings?.pageMotionScale);
      if (!Number.isFinite(value)) return 98;
      return Math.min(100, Math.max(96, value)) / 100;
    },
    pageTransitionName() {
      if (!this.pageMotionEnabled) return 'page-motion-none';
      const preset = this.settings?.pageMotionPreset || 'slide';
      return ['fade', 'scale'].includes(preset)
        ? `page-motion-${preset}`
        : 'page-motion-slide';
    },
    mainStyle() {
      return {
        overflow: this.enableScrolling ? 'auto' : 'hidden',
        '--page-motion-duration': `${this.pageTransitionDuration}ms`,
        '--page-motion-distance': `${this.pageTransitionDistance}px`,
        '--page-motion-scale': this.pageTransitionScale,
        '--scroll-layer-distance': `${this.scrollLayerMotionDistance}px`,
      };
    },
    isAccountLoggedIn() {
      return isAccountLoggedIn();
    },
    showPlayer() {
      return (
        [
          'mv',
          'loginUsername',
          'login',
          'loginAccount',
          'lastfmCallback',
        ].includes(this.$route.name) === false
      );
    },
    enablePlayer() {
      return this.player.enabled && this.$route.name !== 'lastfmCallback';
    },
    showNavbar() {
      return this.$route.name !== 'lastfmCallback';
    },
    showWin32Titlebar() {
      return this.isWindowsPlatform;
    },
  },
  created() {
    this._stopDesktopControls = subscribeDesktopControls(this);
    window.addEventListener('keydown', this.handleKeydown);
    document.addEventListener('copy', this.preventCopy, true);
    document.addEventListener('cut', this.preventCopy, true);
    document.addEventListener('selectstart', this.preventTextSelection, true);
    this.restoreLoginAndFetchData();
  },
  beforeDestroy() {
    this._stopDesktopControls?.();
    window.removeEventListener('keydown', this.handleKeydown);
    document.removeEventListener('copy', this.preventCopy, true);
    document.removeEventListener('cut', this.preventCopy, true);
    document.removeEventListener(
      'selectstart',
      this.preventTextSelection,
      true
    );
    window.clearTimeout(this.restoreMainScrollTimer);
  },
  methods: {
    preventCopy(event) {
      event.preventDefault();
      event.stopPropagation();
      return false;
    },
    preventTextSelection(event) {
      const tagName = event.target?.tagName;
      if (['INPUT', 'TEXTAREA'].includes(tagName)) return true;
      if (event.target?.isContentEditable) return true;
      event.preventDefault();
      return false;
    },
    handleKeydown(e) {
      if ((e.ctrlKey || e.metaKey) && ['KeyC', 'KeyX'].includes(e.code)) {
        this.preventCopy(e);
        return false;
      }
      if (e.code === 'Space') {
        if (e.target.tagName === 'INPUT') return false;
        if (this.$route.name === 'mv') return false;
        e.preventDefault();
        this.player.playOrPause();
      }
    },
    fetchData() {
      if (!isLooseLoggedIn()) return;
      const ensureProfile = this.$store.state.data.user?.userId
        ? Promise.resolve()
        : this.$store.dispatch('fetchUserProfile').catch(error => {
            this.$store.dispatch(
              'showToast',
              `用户资料同步失败：${error?.message || error}`
            );
          });

      ensureProfile.then(() => {
        this.$store.dispatch('fetchLikedSongs');
        this.$store.dispatch('fetchLikedSongsWithDetails');
        this.$store.dispatch('fetchLikedPlaylist');
        if (isAccountLoggedIn()) {
          this.$store.dispatch('fetchLikedAlbums');
          this.$store.dispatch('fetchLikedArtists');
          this.$store.dispatch('fetchLikedMVs');
          this.$store.dispatch('fetchCloudDisk');
        }
      });
    },
    restoreLoginAndFetchData() {
      restorePersistedLoginState()
        .then(restored => {
          if (restored) this.fetchData();
        })
        .catch(error => {
          if (isLoggedIn()) {
            this.fetchData();
            return;
          }
          this.$store.dispatch(
            'showToast',
            `登录状态自动恢复失败：${error?.message || error}`
          );
        })
        .finally(() => {
          this.fetchData();
        });
    },
    handleScroll() {
      this.saveMainScrollPosition();
      this.$refs.scrollbar.handleScroll();
    },
    saveMainScrollPosition(routeKey = this.$route.fullPath) {
      const main = this.$refs.main;
      if (!routeKey || !main) return;
      this.$set(this.mainScrollPositions, routeKey, main.scrollTop || 0);
    },
    restoreMainScrollPosition(routeKey = this.$route.fullPath) {
      window.clearTimeout(this.restoreMainScrollTimer);
      this.restoreMainScrollTimer = window.setTimeout(() => {
        const main = this.$refs.main;
        if (!main) return;
        const top = Number(this.mainScrollPositions[routeKey] || 0);
        main.scrollTo({ top, behavior: 'auto' });
        this.$refs.scrollbar.handleScroll();
      }, this.pageTransitionDuration + 90);
    },
    handlePageLeave(element, done) {
      this.saveMainScrollPosition();
      const extraDelay = this.pageLayeredMotionEnabled ? 180 : 60;
      window.setTimeout(done, this.pageTransitionDuration + extraDelay);
    },
  },
};
</script>

<style lang="scss">
#app {
  width: 100%;
  color: var(--color-text);
  transition: color var(--motion-dur-hover) ease;
  --navbar-top-offset: 30px;
}

#app.now-playing-active nav {
  z-index: 1002;
}

#app.now-playing-active .win32-titlebar .controls .button,
#app.now-playing-active .linux-titlebar .controls .button {
  color: rgba(243, 242, 247, 0.86);
}

#app.now-playing-active .win32-titlebar .controls .button:hover,
#app.now-playing-active .linux-titlebar .controls .button:hover {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.1);
}

#app.now-playing-active .win32-titlebar .controls .button.close:hover,
#app.now-playing-active .linux-titlebar .controls .button.close:hover {
  color: #ff6b7d;
  background: rgba(233, 78, 98, 0.18);
}

#app.compact-navbar {
  --navbar-top-offset: 28px;
}

#app.library-route main.page-layer-motion {
  z-index: 90;
  pointer-events: none;
}

#app.library-route main.page-layer-motion > * {
  pointer-events: auto;
}

#app.compact-navbar nav {
  top: 28px;
}

#app.compact-navbar .win32-titlebar,
#app.compact-navbar .linux-titlebar {
  top: 12px;
}

.window-drag-bar {
  display: none;
}

#app.compact-navbar .window-drag-bar {
  position: fixed;
  top: 0;
  right: 0;
  left: 0;
  display: block;
  height: 32px;
  z-index: 230;
  -webkit-app-region: drag;
  user-select: none;
}

main {
  position: fixed;
  top: 0;
  bottom: 0;
  right: 0;
  left: 0;
  overflow: auto;
  padding: calc(var(--navbar-top-offset) + 68px) clamp(28px, 6.5vw, 96px) 104px;
  box-sizing: border-box;
  scrollbar-width: none; // firefox
}

.about-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  width: 100vw;
  height: 100vh;
  overflow: hidden;
}

@media (max-width: 1336px) {
  main {
    padding: calc(var(--navbar-top-offset) + 68px) clamp(24px, 5vw, 56px) 104px;
  }
}

main::-webkit-scrollbar {
  width: 0px;
}

.slide-up-enter-active {
  transition: transform var(--motion-dur-overlay, 420ms) var(--motion-ease-enter, cubic-bezier(0.22, 1, 0.36, 1)),
    opacity var(--motion-dur-overlay, 420ms) var(--motion-ease-enter, cubic-bezier(0.22, 1, 0.36, 1));
  will-change: transform, opacity;
}
.slide-up-leave-active {
  transition: transform var(--motion-dur-layout, 360ms) var(--motion-ease-switch, cubic-bezier(0.2, 0, 0, 1)),
    opacity var(--motion-dur-layout, 360ms) var(--motion-ease-switch, cubic-bezier(0.2, 0, 0, 1));
  will-change: transform, opacity;
}
.slide-up-enter,
.slide-up-leave-to {
  transform: translate3d(0, 32px, 0) scale(0.985);
  opacity: 0;
}

.page-motion-slide-enter-active,
.page-motion-slide-leave-active,
.page-motion-fade-enter-active,
.page-motion-fade-leave-active,
.page-motion-scale-enter-active,
.page-motion-scale-leave-active {
  transition: opacity var(--page-motion-duration)
      cubic-bezier(0.22, 0.9, 0.25, 1),
    transform var(--page-motion-duration) cubic-bezier(0.22, 0.9, 0.25, 1);
  will-change: opacity, transform;
}

.page-motion-slide-enter,
.page-motion-slide-leave-to {
  opacity: 0;
  transform: translate3d(0, var(--page-motion-distance), 0);
}

.page-motion-fade-enter,
.page-motion-fade-leave-to {
  opacity: 0;
}

.page-motion-scale-enter,
.page-motion-scale-leave-to {
  opacity: 0;
  transform: scale(var(--page-motion-scale));
  transform-origin: 50% 42%;
}

.page-motion-none-enter-active,
.page-motion-none-leave-active {
  transition: none;
}

main.page-layer-motion .page-motion-slide-enter-active > *,
main.page-layer-motion .page-motion-fade-enter-active > *,
main.page-layer-motion .page-motion-scale-enter-active > * {
  animation: pageLayerFloatIn calc(var(--page-motion-duration) + 120ms)
    cubic-bezier(0.22, 0.9, 0.25, 1) both;
  will-change: opacity, transform;
}

main.page-layer-motion .page-motion-slide-enter-active > :nth-child(1),
main.page-layer-motion .page-motion-fade-enter-active > :nth-child(1),
main.page-layer-motion .page-motion-scale-enter-active > :nth-child(1) {
  animation-delay: 20ms;
}

main.page-layer-motion .page-motion-slide-enter-active > :nth-child(2),
main.page-layer-motion .page-motion-fade-enter-active > :nth-child(2),
main.page-layer-motion .page-motion-scale-enter-active > :nth-child(2) {
  animation-delay: 70ms;
}

main.page-layer-motion .page-motion-slide-enter-active > :nth-child(3),
main.page-layer-motion .page-motion-fade-enter-active > :nth-child(3),
main.page-layer-motion .page-motion-scale-enter-active > :nth-child(3) {
  animation-delay: 120ms;
}

main.page-layer-motion .page-motion-slide-enter-active > :nth-child(4),
main.page-layer-motion .page-motion-fade-enter-active > :nth-child(4),
main.page-layer-motion .page-motion-scale-enter-active > :nth-child(4) {
  animation-delay: 170ms;
}

main.page-layer-motion .page-motion-slide-enter-active > :nth-child(n + 5),
main.page-layer-motion .page-motion-fade-enter-active > :nth-child(n + 5),
main.page-layer-motion .page-motion-scale-enter-active > :nth-child(n + 5) {
  animation-delay: 220ms;
}

@keyframes pageLayerFloatIn {
  0% {
    opacity: 0;
    transform: translate3d(0, calc(var(--page-motion-distance) * 0.9), 0);
  }
  100% {
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }
}
</style>
