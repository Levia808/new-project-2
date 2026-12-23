<template>
  <div class="player" @click="handleClick" @mousedown="handleMouseDown">
    <div
      class="progress-bar"
      :class="{
        nyancat: settings.nyancatStyle,
        'nyancat-stop': settings.nyancatStyle && !player.playing,
      }"
      @click.stop
    >
      <vue-slider
        v-model="player.progress"
        :min="0"
        :max="player.currentTrackDuration"
        :interval="1"
        :drag-on-click="true"
        :duration="0"
        :dot-size="12"
        :height="2"
        :tooltip-formatter="formatTrackTime"
        :lazy="true"
        :silent="true"
      ></vue-slider>
    </div>
    <div class="controls">
      <div class="playing">
        <div class="container" @click.stop>
          <img
            :src="currentTrack.al && currentTrack.al.picUrl | resizeImage(224)"
            alt="打开播放页"
            role="button"
            tabindex="0"
            loading="lazy"
            @click="toggleLyrics"
            @keydown.enter.stop.prevent="toggleLyrics"
            @keydown.space.stop.prevent="toggleLyrics"
          />
          <div class="track-info" :title="audioSource">
            <div
              :class="['name', { 'has-list': hasList() }]"
              @click="hasList() && goToList()"
            >
              {{ currentTrack.name }}
            </div>
            <div class="artist">
              <span
                v-for="(ar, index) in currentTrack.ar"
                :key="ar.id"
                @click="ar.id && goToArtist(ar.id)"
              >
                <span :class="{ ar: ar.id }"> {{ ar.name }} </span
                ><span v-if="index !== currentTrack.ar.length - 1">, </span>
              </span>
            </div>
          </div>
          <div class="like-button">
            <button-icon
              :title="
                player.isCurrentTrackLiked
                  ? $t('player.unlike')
                  : $t('player.like')
              "
              @click.native="likeATrack(player.currentTrack.id)"
            >
              <svg-icon
                v-show="!player.isCurrentTrackLiked"
                icon-class="heart"
              ></svg-icon>
              <svg-icon
                v-show="player.isCurrentTrackLiked"
                icon-class="heart-solid"
              ></svg-icon>
            </button-icon>
          </div>
        </div>
        <div class="blank"></div>
      </div>
      <div class="middle-control-buttons">
        <div class="blank"></div>
        <div class="container" @click.stop>
          <button-icon
            v-show="!player.isPersonalFM"
            :title="$t('player.previous')"
            @click.native="playPrevTrack"
            ><svg-icon icon-class="previous"
          /></button-icon>
          <button-icon
            v-show="player.isPersonalFM"
            title="不喜欢"
            @click.native="moveToFMTrash"
            ><svg-icon icon-class="thumbs-down"
          /></button-icon>
          <button-icon
            class="play"
            :title="$t(player.playing ? 'player.pause' : 'player.play')"
            @click.native="playOrPause"
          >
            <svg-icon :icon-class="player.playing ? 'pause' : 'play'"
          /></button-icon>
          <button-icon :title="$t('player.next')" @click.native="playNextTrack"
            ><svg-icon icon-class="next"
          /></button-icon>
        </div>
        <div class="blank"></div>
      </div>
      <div class="right-control-buttons">
        <div class="blank"></div>
        <div class="container" @click.stop>
          <button-icon
            :title="$t('player.nextUp')"
            :class="{
              active: $route.name === 'next',
              disabled: player.isPersonalFM,
            }"
            @click.native="goToNextTracksPage"
            ><svg-icon icon-class="list"
          /></button-icon>
          <button-icon
            :class="{
              active: player.repeatMode !== 'off',
              disabled: player.isPersonalFM,
            }"
            :title="
              player.repeatMode === 'one'
                ? $t('player.repeatTrack')
                : $t('player.repeat')
            "
            @click.native="switchRepeatMode"
          >
            <svg-icon
              v-show="player.repeatMode !== 'one'"
              icon-class="repeat"
            />
            <svg-icon
              v-show="player.repeatMode === 'one'"
              icon-class="repeat-1"
            />
          </button-icon>
          <button-icon
            :class="{ active: player.shuffle, disabled: player.isPersonalFM }"
            :title="$t('player.shuffle')"
            @click.native="switchShuffle"
            ><svg-icon icon-class="shuffle"
          /></button-icon>
          <button-icon
            v-if="settings.enableReversedMode"
            :class="{ active: player.reversed, disabled: player.isPersonalFM }"
            :title="$t('player.reversed')"
            @click.native="switchReversed"
            ><svg-icon icon-class="sort-up"
          /></button-icon>
          <div ref="qualityControl" class="quality-control" @click.stop>
            <button-icon
              class="quality-button"
              :class="{ active: showQualityMenu }"
              :title="`音质：${currentQuality.label}`"
              @click.native="toggleQualityMenu"
            >
              <span class="quality-button-mark">{{ currentQuality.mark }}</span>
            </button-icon>
            <transition name="quality-menu">
              <div
                v-if="showQualityMenu"
                class="quality-popover"
                role="menu"
                aria-label="音质选择"
              >
                <div class="quality-head">
                  <strong>音质</strong>
                  <span>当前：{{ currentQuality.label }}</span>
                </div>
                <div class="quality-list">
                  <button
                    v-for="profile in qualityProfiles"
                    :key="profile.value"
                    class="quality-row"
                    :class="{
                      selected: isQualitySelected(profile),
                      disabled: !isQualityAvailable(profile),
                    }"
                    type="button"
                    role="menuitemradio"
                    :aria-checked="isQualitySelected(profile)"
                    :disabled="!isQualityAvailable(profile)"
                    :title="
                      !isQualityAvailable(profile)
                        ? getQualityUnavailableReason(profile)
                        : profile.description
                    "
                    @click="selectQuality(profile)"
                  >
                    <span class="q-icon">
                      <span
                        class="official-quality-mark"
                        :class="profile.markClass"
                        >{{ profile.mark }}</span
                      >
                    </span>
                    <span class="q-radio" aria-hidden="true"></span>
                    <span class="q-title">
                      <strong>{{ profile.label }}</strong>
                      <span>{{ profile.description }}</span>
                    </span>
                    <span class="q-badge">{{ profile.badge }}</span>
                  </button>
                </div>
                <div class="quality-foot">
                  切换后会清理旧音源缓存；下一次解析或切歌使用新音质。
                </div>
              </div>
            </transition>
          </div>
          <div class="volume-control">
            <button-icon :title="$t('player.mute')" @click.native="mute">
              <svg-icon v-show="volume > 0.5" icon-class="volume" />
              <svg-icon v-show="volume === 0" icon-class="volume-mute" />
              <svg-icon
                v-show="volume <= 0.5 && volume !== 0"
                icon-class="volume-half"
              />
            </button-icon>
            <div class="volume-bar">
              <vue-slider
                v-model="volume"
                :min="0"
                :max="1"
                :interval="0.01"
                :drag-on-click="true"
                :duration="0"
                tooltip="none"
                :dot-size="12"
              ></vue-slider>
            </div>
          </div>

          <button-icon
            class="lyrics-button"
            title="歌词"
            style="margin-left: 12px"
            @click.native="toggleLyrics"
            ><svg-icon icon-class="arrow-up"
          /></button-icon>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { mapState, mapMutations, mapActions } from 'vuex';
import '@/assets/css/slider.css';

import ButtonIcon from '@/components/ButtonIcon.vue';
import VueSlider from 'vue-slider-component';
import { goToListSource, hasListSource } from '@/utils/playList';
import { formatTrackTime } from '@/utils/common';
import { clearDB } from '@/utils/db';

const QUALITY_PROFILES = [
  {
    value: 'exhigh',
    label: '高音质',
    mark: 'HQ',
    badge: '320K',
    description: '320 kbps，兼容性优先，非会员可用概率最高',
  },
  {
    value: 'lossless',
    label: '无损',
    mark: 'SQ',
    badge: 'FLAC',
    description: 'FLAC，保留 CD 级动态与细节',
  },
  {
    value: 'hires',
    label: 'Hi-Res',
    mark: 'Hi-Res',
    markClass: 'long',
    badge: 'HR',
    description: '高解析规格，优先请求 hires 档位',
  },
  {
    value: 'sky',
    label: '沉浸环绕声',
    mark: '沉浸',
    markClass: 'zh',
    badge: 'SUR',
    description: '多声道空间感，失败时提示可降级项',
  },
  {
    value: 'jyeffect',
    label: '高清环绕声',
    mark: '环绕',
    markClass: 'zh',
    badge: 'HD',
    description: '网易云空间音频档位，按账号与曲目权限判断',
  },
  {
    value: 'jymaster',
    label: '超清母带',
    mark: 'MASTER',
    markClass: 'long',
    badge: 'MST',
    description: '优先请求 master 档，展示会员权限状态',
  },
  {
    value: 'dolby',
    label: '杜比全景声',
    mark: 'ATMOS',
    markClass: 'long',
    badge: 'VIP',
    description: '需要账号权限；不可用时保持可读但不可静默失败',
    requiresMember: true,
  },
  {
    value: 'vivid',
    label: '臻音全景声',
    mark: '臻音',
    markClass: 'zh',
    badge: 'VIP',
    description: '黑胶会员空间音频权益，失败时明确提示原因',
    requiresMember: true,
  },
];

function normalizeQualityValue(value) {
  const raw = String(value ?? 'exhigh')
    .trim()
    .toLowerCase();
  const mapper = {
    128000: 'standard',
    192000: 'higher',
    320000: 'exhigh',
    350000: 'lossless',
    999000: 'hires',
    flac: 'lossless',
    jysurround: 'vivid',
  };
  return mapper[raw] || raw;
}

export default {
  name: 'Player',
  components: {
    ButtonIcon,
    VueSlider,
  },
  data() {
    return {
      mouseDownTarget: null,
      showQualityMenu: false,
      qualityProfiles: QUALITY_PROFILES,
    };
  },
  computed: {
    ...mapState(['player', 'settings', 'data']),
    currentTrack() {
      return this.player.currentTrack;
    },
    volume: {
      get() {
        return this.player.volume;
      },
      set(value) {
        this.player.volume = value;
      },
    },
    playing() {
      return this.player.playing;
    },
    currentQuality() {
      const current = normalizeQualityValue(this.settings.musicQuality);
      return (
        this.qualityProfiles.find(profile => profile.value === current) ||
        this.qualityProfiles[0]
      );
    },
    trackQualityAvailability() {
      return this.$store.state.currentTrackQualityAvailability || {};
    },
    currentQualityMap() {
      const map =
        this.trackQualityAvailability.qualityMap ||
        this.trackQualityAvailability.quality_map ||
        {};
      return this.qualityProfiles.reduce((acc, profile) => {
        const availability = map[profile.value] || {};
        acc[profile.value] = {
          ...profile,
          ...availability,
          level: availability.level || profile.value,
          available:
            availability.available !== undefined
              ? Boolean(availability.available)
              : profile.value === '320000',
          reason: availability.reason || availability.message || '',
        };
        return acc;
      }, {});
    },
    availableQualityLevels() {
      return [
        ...(Array.isArray(this.trackQualityAvailability.availableLevels)
          ? this.trackQualityAvailability.availableLevels
          : []),
      ]
        .map(level => String(level))
        .filter(Boolean);
    },
    unavailableQualityLevels() {
      return [
        ...(Array.isArray(this.trackQualityAvailability.unavailableLevels)
          ? this.trackQualityAvailability.unavailableLevels
          : []),
      ]
        .map(level => String(level))
        .filter(Boolean);
    },
    audioSource() {
      return this.player._howler?._src.includes('kuwo.cn')
        ? '音源来自酷我音乐'
        : '';
    },
  },
  mounted() {
    this.setupMediaControls();
    window.addEventListener('keydown', this.handleKeydown);
    window.addEventListener('click', this.handleWindowClick, true);
  },
  beforeDestroy() {
    window.removeEventListener('keydown', this.handleKeydown);
    window.removeEventListener('click', this.handleWindowClick, true);
  },
  methods: {
    ...mapMutations(['toggleLyrics']),
    ...mapActions(['showToast', 'likeATrack']),
    handleClick(event) {
      if (this.showQualityMenu) {
        this.showQualityMenu = false;
        return;
      }
      if (event.target == this.mouseDownTarget) {
        this.toggleLyrics();
      }
    },
    handleMouseDown(event) {
      this.mouseDownTarget = event.target;
    },
    handleWindowClick(event) {
      if (!this.showQualityMenu) return;
      const control = this.$refs.qualityControl;
      if (control && !control.contains(event.target)) {
        this.showQualityMenu = false;
      }
    },
    playPrevTrack() {
      this.player.playPrevTrack();
    },
    playOrPause() {
      this.player.playOrPause();
    },
    playNextTrack() {
      if (this.player.isPersonalFM) {
        this.player.playNextFMTrack();
      } else {
        this.player.playNextTrack();
      }
    },
    goToNextTracksPage() {
      if (this.player.isPersonalFM) return;
      this.$route.name === 'next'
        ? this.$router.go(-1)
        : this.$router.push({ name: 'next' });
    },
    formatTrackTime(value) {
      return formatTrackTime(value);
    },
    hasList() {
      return hasListSource();
    },
    goToList() {
      goToListSource();
    },
    goToArtist(id) {
      this.$router.push({ path: '/artist/' + id });
    },
    moveToFMTrash() {
      this.player.moveToFMTrash();
    },
    switchRepeatMode() {
      this.player.switchRepeatMode();
    },
    switchShuffle() {
      this.player.switchShuffle();
    },
    switchReversed() {
      this.player.switchReversed();
    },
    toggleQualityMenu() {
      this.showQualityMenu = !this.showQualityMenu;
    },
    isQualitySelected(profile) {
      return (
        normalizeQualityValue(this.settings.musicQuality) === profile.value
      );
    },
    isQualityAvailable(profile) {
      const item = this.currentQualityMap[profile.value] || profile;
      if (item.supported === false) return false;
      if (item.available === true) return true;
      if (this.availableQualityLevels.length > 0) {
        return this.availableQualityLevels.includes(String(profile.value));
      }
      if (this.unavailableQualityLevels.length > 0) {
        return !this.unavailableQualityLevels.includes(String(profile.value));
      }
      if (item.available === false) return false;
      return profile.value === '320000';
    },
    selectQuality(profile) {
      if (!this.isQualityAvailable(profile)) {
        const item = this.currentQualityMap[profile.value] || profile;
        this.showToast(item.reason || `${profile.label} 当前不可用`);
        return;
      }
      if (this.isQualitySelected(profile)) {
        this.showQualityMenu = false;
        return;
      }

      this.$store.commit('changeMusicQuality', profile.value);
      clearDB().catch(error => {
        this.showToast(`清理旧音源缓存失败：${error?.message || error}`);
      });
      this.showQualityMenu = false;
      this.showToast(`已切换音质：${profile.label}。下一次解析或切歌生效。`);
    },
    getBestAvailableQuality(profile = null) {
      const ordered = this.qualityProfiles.map(item => item.value);
      const selected = profile ? String(profile.value) : '';
      const current =
        this.currentQualityMap[selected] ||
        this.currentQualityMap[this.currentQuality.value] ||
        {};
      if (selected && this.isQualityAvailable(profile)) {
        return selected;
      }
      if (current.available && current.level) {
        return current.level;
      }
      for (const level of ordered) {
        const candidate = this.currentQualityMap[level] || {};
        if (candidate.available !== false) return level;
      }
      return this.trackQualityAvailability.fallbackLevel || '320000';
    },
    getQualityUnavailableReason(profile) {
      const item = this.currentQualityMap[profile.value] || profile;
      return item.reason || item.message || `${profile.label} 当前不可用`;
    },
    mute() {
      this.player.mute();
    },

    setupMediaControls() {
      if ('mediaSession' in navigator) {
        navigator.mediaSession.setActionHandler('play', () => {
          this.playOrPause();
        });
        navigator.mediaSession.setActionHandler('pause', () => {
          this.playOrPause();
        });
        navigator.mediaSession.setActionHandler('previoustrack', () => {
          this.playPrevTrack();
        });
        navigator.mediaSession.setActionHandler('nexttrack', () => {
          this.playNextTrack();
        });
      }
    },

    handleKeydown(event) {
      if (event.code === 'Escape' && this.showQualityMenu) {
        this.showQualityMenu = false;
        return;
      }
      switch (event.code) {
        case 'MediaPlayPause':
          this.playOrPause();
          break;
        case 'MediaTrackPrevious':
          this.playPrevTrack();
          break;
        case 'MediaTrackNext':
          this.playNextTrack();
          break;
        default:
          break;
      }
    },
  },
};
</script>

<style lang="scss" scoped>
.player {
  position: fixed;
  bottom: 0;
  right: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-around;
  height: 70px;
  backdrop-filter: saturate(180%) blur(26px);
  -webkit-backdrop-filter: saturate(180%) blur(26px);
  background-color: var(--color-navbar-bg);
  border-top: 1px solid var(--color-border-hairline);
  z-index: 100;
}

@supports (-moz-appearance: none) {
  .player {
    background-color: var(--color-surface);
  }
}

.progress-bar {
  margin-top: -6px;
  margin-bottom: -6px;
  width: 100%;
}

.controls {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  height: 100%;
  padding: 0 clamp(28px, 6.5vw, 96px);
}

@media (max-width: 1336px) {
  .controls {
    padding: 0 clamp(24px, 5vw, 56px);
  }
}

.blank {
  flex-grow: 1;
}

.playing {
  display: flex;
}

.playing .container {
  display: flex;
  align-items: center;
  img {
    height: 46px;
    width: 46px;
    object-fit: cover;
    border-radius: var(--radius-sm, 8px);
    box-shadow: var(--shadow-sm);
    cursor: pointer;
    user-select: none;
    transition: transform var(--motion-dur-hover, 130ms) ease;
    &:hover {
      transform: scale(1.04);
    }
  }
  .track-info {
    height: 46px;
    margin-left: 12px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    .name {
      font-weight: 640;
      font-size: 14px;
      color: var(--color-text);
      margin-bottom: 3px;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 1;
      overflow: hidden;
      word-break: break-all;
    }
    .has-list {
      cursor: pointer;
      &:hover {
        text-decoration: underline;
      }
    }
    .artist {
      font-size: 12px;
      color: var(--color-secondary);
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 1;
      overflow: hidden;
      word-break: break-all;
      span.ar {
        cursor: pointer;
        &:hover {
          color: var(--color-text);
          text-decoration: underline;
        }
      }
    }
  }
}

.middle-control-buttons {
  display: flex;
}

.middle-control-buttons .container {
  flex: 1;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 0 8px;
  .button-icon {
    margin: 0 6px;
  }
  .play {
    height: 40px;
    width: 40px;
    border-radius: 50%;
    background: var(--color-text);
    color: var(--color-body-bg);
    transition: transform var(--motion-dur-hover, 130ms) ease,
      background var(--motion-dur-hover, 130ms) ease;
    .svg-icon {
      width: 18px;
      height: 18px;
      color: var(--color-body-bg);
    }
    &:hover {
      background: var(--color-primary);
      .svg-icon {
        color: #ffffff;
      }
    }
    &:active {
      transform: scale(0.94);
    }
  }
}

.right-control-buttons {
  display: flex;
}

.right-control-buttons .container {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  .expand {
    margin-left: 24px;
    .svg-icon {
      height: 24px;
      width: 24px;
    }
  }
  .active .svg-icon {
    color: var(--color-primary);
  }
  .volume-control {
    margin-left: 4px;
    display: flex;
    align-items: center;
    .volume-bar {
      width: 84px;
    }
  }
}

.quality-control {
  position: relative;
  display: flex;
  align-items: center;
  margin-left: 4px;
}

.quality-button {
  &.active .quality-button-mark {
    color: var(--color-primary);
    border-color: currentColor;
  }
}

.quality-button-mark,
.official-quality-mark {
  min-width: 30px;
  height: 18px;
  padding: 0 6px;
  border: 1px solid var(--color-border-subtle);
  border-radius: 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--color-secondary);
  font-family: Barlow, 'Arial Narrow', 'Microsoft YaHei', sans-serif;
  font-size: 9px;
  font-weight: 760;
  line-height: 1;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.quality-button-mark {
  color: var(--color-text);
  opacity: 0.84;
}

.official-quality-mark.long {
  min-width: 34px;
  font-size: 8px;
  letter-spacing: 0;
}

.official-quality-mark.zh {
  min-width: 28px;
  font-size: 9px;
  font-weight: 700;
}

.quality-popover {
  position: absolute;
  right: -118px;
  bottom: 48px;
  width: 376px;
  padding: 10px;
  border-radius: var(--radius-lg, 16px);
  border: 1px solid var(--color-border-hairline);
  background: var(--color-navbar-bg);
  backdrop-filter: saturate(180%) blur(28px);
  -webkit-backdrop-filter: saturate(180%) blur(28px);
  box-shadow: var(--shadow-lg);
  color: var(--color-text);
  z-index: 110;
}

.quality-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 8px 6px;
  strong {
    font-size: 13px;
    font-weight: 700;
  }
  span {
    color: var(--color-secondary);
    font-size: 12px;
  }
}

.quality-list {
  display: grid;
  gap: 6px;
}

.quality-row {
  position: relative;
  display: grid;
  grid-template-columns: 42px 18px minmax(0, 1fr) auto;
  gap: 9px;
  align-items: center;
  min-height: 48px;
  padding: 7px 10px;
  border: 1px solid var(--color-border-hairline);
  border-radius: var(--radius-md, 12px);
  color: var(--color-text);
  background: var(--color-surface);
  text-align: left;
  cursor: pointer;
  overflow: hidden;
  transition: background var(--motion-dur-hover, 130ms) ease,
    border-color var(--motion-dur-hover, 130ms) ease,
    transform var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease;
  > span {
    position: relative;
    z-index: 1;
  }
  &:hover {
    border-color: var(--color-border-subtle);
    background: var(--color-surface-subtle);
  }
  &:active {
    transform: scale(0.985);
  }
  &:disabled {
    cursor: not-allowed;
    opacity: 0.42;
    transform: none;
    box-shadow: none;
    &:hover {
      border-color: var(--color-border-hairline);
      background: var(--color-surface);
      transform: none;
    }
  }
  &.selected {
    color: var(--color-primary);
    border-color: var(--color-border-focus);
    background: var(--color-primary-bg);
  }
  &.disabled {
    opacity: 0.58;
  }
}

.q-icon {
  width: 38px;
  height: 24px;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-surface-subtle);
}

.quality-row.selected .q-icon {
  background: var(--color-primary-bg-for-transparent);
}

.q-radio {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 2px solid var(--color-border-subtle);
  background: transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: border-color var(--motion-dur-icon, 160ms) ease,
    background var(--motion-dur-icon, 160ms) ease;
  &::after {
    content: '';
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--color-primary);
    transform: scale(0);
    transition: transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
  }
}

.quality-row.selected .q-radio {
  border-color: var(--color-primary);
  background: var(--color-primary-bg);
  &::after {
    transform: scale(1);
  }
}

.q-title {
  min-width: 0;
  strong,
  span {
    display: block;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  strong {
    margin-bottom: 2px;
    font-size: 13px;
    font-weight: 660;
  }
  span {
    color: var(--color-secondary);
    font-size: 11px;
  }
}

.quality-row.selected .q-title {
  strong {
    color: var(--color-text);
  }
  span {
    color: var(--color-primary);
  }
}

.q-badge {
  min-width: 34px;
  height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--color-secondary);
  background: var(--color-surface-subtle);
  font-size: 11px;
  font-weight: 700;
}

.quality-foot {
  margin-top: 8px;
  padding: 0 8px;
  color: var(--color-secondary);
  font-size: 11px;
  line-height: 1.45;
}

.quality-menu-enter-active,
.quality-menu-leave-active {
  transition: opacity var(--motion-dur-icon, 160ms) var(--motion-ease-enter),
    transform var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
}

.quality-menu-enter,
.quality-menu-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.98);
}

.like-button {
  margin-left: 14px;
}

.button-icon.disabled {
  cursor: default;
  opacity: 0.38;
  &:hover {
    background: none;
  }
  &:active {
    transform: unset;
  }
}
</style>
