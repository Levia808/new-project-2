<template>
  <div class="track-list">
    <ContextMenu ref="menu">
      <div v-show="type !== 'cloudDisk'" class="item-info">
        <img
          :src="rightClickedTrackComputed.al.picUrl | resizeImage(224)"
          loading="lazy"
        />
        <div class="info">
          <div class="title">{{ rightClickedTrackComputed.name }}</div>
          <div class="subtitle">{{ rightClickedTrackComputed.ar[0].name }}</div>
        </div>
      </div>
      <hr v-show="type !== 'cloudDisk'" />
      <div class="item" @click="play">{{ $t('contextMenu.play') }}</div>
      <div class="item" @click="addToQueue">{{
        $t('contextMenu.addToQueue')
      }}</div>
      <div v-show="type !== 'cloudDisk'" class="item" @click="downloadTrack">
        下载当前音质
      </div>
      <el-popover
        ref="qualitySubmenuPopover"
        :visible="qualitySubmenuOpen"
        trigger="manual"
        placement="right-start"
        :offset="4"
        :width="214"
        :show-arrow="false"
        :teleported="true"
        popper-class="aria-context-menu-portal quality-download-popper"
        @update:visible="qualitySubmenuOpen = $event"
      >
        <template #reference>
          <button
            v-show="type !== 'cloudDisk'"
            class="item quality-menu-item"
            :class="{ active: qualitySubmenuOpen }"
            type="button"
            role="menuitem"
            aria-haspopup="menu"
            :aria-expanded="qualitySubmenuOpen"
            @mouseenter="openDownloadQualityMenu"
            @focus="openDownloadQualityMenu"
            @click.stop
            @keydown.right.stop.prevent="focusFirstQualityOption"
          >
            <span>以该音质下载</span>
            <span class="quality-menu-arrow" aria-hidden="true">›</span>
          </button>
        </template>
        <div
          ref="qualitySubmenu"
          class="quality-submenu"
          role="menu"
          @click.stop
        >
          <div v-if="qualityMenuLoading" class="quality-submenu-state">
            正在检测可用音质...
          </div>
          <div v-else-if="qualityMenuError" class="quality-submenu-state error">
            {{ qualityMenuError }}
          </div>
          <div
            v-else-if="qualityDownloadProfiles.length === 0"
            class="quality-submenu-state"
          >
            当前歌曲没有可用下载音质
          </div>
          <template v-else>
            <button
              v-for="profile in qualityDownloadProfiles"
              :key="profile.level"
              type="button"
              class="quality-download-item item"
              role="menuitem"
              @mousedown.stop.prevent="downloadTrackByQuality(profile)"
            >
              <span class="quality-download-name">{{ profile.name }}</span>
              <span class="quality-download-meta">{{
                profile.size_formatted || profile.level
              }}</span>
            </button>
          </template>
          <div
            v-if="qualityMenuHint && !qualityMenuLoading && !qualityMenuError"
            class="quality-submenu-hint"
          >
            {{ qualityMenuHint }}
          </div>
        </div>
      </el-popover>
      <div
        v-if="extraContextMenuItem.includes('removeTrackFromQueue')"
        class="item"
        @click="removeTrackFromQueue"
        >从队列删除</div
      >
      <hr v-show="type !== 'cloudDisk'" />
      <div
        v-show="!isRightClickedTrackLiked && type !== 'cloudDisk'"
        class="item"
        @click="like"
      >
        {{ $t('contextMenu.saveToMyLikedSongs') }}
      </div>
      <div
        v-show="isRightClickedTrackLiked && type !== 'cloudDisk'"
        class="item"
        @click="like"
      >
        {{ $t('contextMenu.removeFromMyLikedSongs') }}
      </div>
      <div
        v-if="extraContextMenuItem.includes('removeTrackFromPlaylist')"
        class="item"
        @click="removeTrackFromPlaylist"
        >从歌单中删除</div
      >
      <div
        v-show="type !== 'cloudDisk'"
        class="item"
        @click="addTrackToPlaylist"
        >{{ $t('contextMenu.addToPlaylist') }}</div
      >
      <div v-show="type !== 'cloudDisk'" class="item" @click="copyLink">{{
        $t('contextMenu.copyUrl')
      }}</div>
      <div
        v-if="extraContextMenuItem.includes('removeTrackFromCloudDisk')"
        class="item"
        @click="removeTrackFromCloudDisk"
        >从云盘中删除</div
      >
    </ContextMenu>

    <div
      v-if="virtual"
      ref="virtualScroller"
      class="track-list-virtual"
      :style="virtualScrollerStyle"
      @scroll.passive="handleVirtualScroll"
    >
      <div class="track-list-virtual-spacer" :style="virtualSpacerStyle">
        <div class="track-list-virtual-window" :style="virtualWindowStyle">
          <TrackListItem
            v-for="entry in visibleTrackEntries"
            :key="
              itemKey === 'id'
                ? entry.track.id
                : `${entry.track.id}${entry.index}`
            "
            :track-prop="entry.track"
            :track-no="entry.index + 1"
            :highlight-playing-track="highlightPlayingTrack"
            @dblclick.native="playThisList(entry.track.id || entry.track.songId)"
            @click.right.native="openMenu($event, entry.track, entry.index)"
          />
        </div>
      </div>
    </div>

    <div v-else :style="listStyles">
      <TrackListItem
        v-for="(track, index) in tracks"
        :key="itemKey === 'id' ? track.id : `${track.id}${index}`"
        :track-prop="track"
        :track-no="index + 1"
        :highlight-playing-track="highlightPlayingTrack"
        @dblclick.native="playThisList(track.id || track.songId)"
        @click.right.native="openMenu($event, track, index)"
      />
    </div>
  </div>
</template>

<script>
import { mapActions, mapMutations, mapState } from 'vuex';
import { ElPopover } from 'element-plus';
import 'element-plus/es/components/popover/style/css';
import { addOrRemoveTrackFromPlaylist } from '@/api/playlist';
import { cloudDiskTrackDelete } from '@/api/user';
import {
  createDownloadTask,
  normalizeNeteaseUrlQuality,
  getSongQualityAvailability,
} from '@/api/neteaseUrl';
import { isAccountLoggedIn } from '@/utils/auth';

import TrackListItem from '@/components/TrackListItem.vue';
import ContextMenu from '@/components/ContextMenu.vue';
import locale from '@/locale';

export default {
  name: 'TrackList',
  components: {
    TrackListItem,
    ContextMenu,
    ElPopover,
  },
  props: {
    tracks: {
      type: Array,
      default: () => {
        return [];
      },
    },
    type: {
      type: String,
      default: 'tracklist',
    }, // tracklist | album | playlist | cloudDisk
    id: {
      type: Number,
      default: 0,
    },
    dbclickTrackFunc: {
      type: String,
      default: 'default',
    },
    albumObject: {
      type: Object,
      default: () => {
        return {
          artist: {
            name: '',
          },
        };
      },
    },
    extraContextMenuItem: {
      type: Array,
      default: () => {
        return [
          // 'removeTrackFromPlaylist'
          // 'removeTrackFromQueue'
          // 'removeTrackFromCloudDisk'
        ];
      },
    },
    columnNumber: {
      type: Number,
      default: 4,
    },
    highlightPlayingTrack: {
      type: Boolean,
      default: true,
    },
    itemKey: {
      type: String,
      default: 'id',
    },
    virtual: {
      type: Boolean,
      default: false,
    },
    virtualItemSize: {
      type: Number,
      default: 64,
    },
    virtualKeeps: {
      type: Number,
      default: 64,
    },
    virtualHeight: {
      type: [Number, String],
      default: '100%',
    },
    virtualInitialOffset: {
      type: Number,
      default: 0,
    },
  },
  data() {
    return {
      rightClickedTrack: {
        id: 0,
        name: '',
        ar: [{ name: '' }],
        al: { picUrl: '' },
      },
      rightClickedTrackIndex: -1,
      listStyles: {},
      qualityMenuLoading: false,
      qualityMenuError: '',
      qualityMenuHint: '',
      qualityDownloadProfiles: [],
      qualityAvailabilityToken: 0,
      qualitySubmenuOpen: false,
      virtualScrollTop: 0,
      virtualViewportHeight: 0,
      virtualResizeFrame: null,
    };
  },
  computed: {
    ...mapState(['liked', 'player']),
    isRightClickedTrackLiked() {
      return this.liked.songs.includes(this.rightClickedTrack?.id);
    },
    rightClickedTrackComputed() {
      return this.type === 'cloudDisk'
        ? {
            id: 0,
            name: '',
            ar: [{ name: '' }],
            al: { picUrl: '' },
          }
        : this.rightClickedTrack;
    },
    resolvedVirtualHeight() {
      return typeof this.virtualHeight === 'number'
        ? `${this.virtualHeight}px`
        : this.virtualHeight;
    },
    virtualScrollerStyle() {
      return {
        height: this.resolvedVirtualHeight,
      };
    },
    virtualTotalHeight() {
      return this.tracks.length * this.virtualItemSize;
    },
    virtualStartIndex() {
      const raw = Math.floor(this.virtualScrollTop / this.virtualItemSize) - 8;
      return Math.min(Math.max(raw, 0), Math.max(this.tracks.length - 1, 0));
    },
    virtualEndIndex() {
      const visibleCount = Math.ceil(
        this.virtualViewportHeight / this.virtualItemSize
      );
      const desired = Math.max(this.virtualKeeps, visibleCount + 16);
      return Math.min(this.virtualStartIndex + desired, this.tracks.length);
    },
    virtualOffsetTop() {
      return this.virtualStartIndex * this.virtualItemSize;
    },
    visibleTrackEntries() {
      return this.tracks
        .slice(this.virtualStartIndex, this.virtualEndIndex)
        .map((track, i) => ({
          track,
          index: this.virtualStartIndex + i,
        }));
    },
    virtualSpacerStyle() {
      return {
        height: `${this.virtualTotalHeight}px`,
      };
    },
    virtualWindowStyle() {
      return {
        transform: `translate3d(0, ${this.virtualOffsetTop}px, 0)`,
      };
    },
  },
  created() {
    if (this.type === 'tracklist') {
      this.listStyles = {
        display: 'grid',
        gap: '4px',
        gridTemplateColumns: `repeat(${this.columnNumber}, 1fr)`,
      };
    }
  },
  mounted() {
    this.refreshVirtualList();
    window.addEventListener('resize', this.requestVirtualRefresh, {
      passive: true,
    });
    this.$nextTick(() => this.scrollToVirtualOffset(this.virtualInitialOffset));
  },
  beforeDestroy() {
    window.removeEventListener('resize', this.requestVirtualRefresh);
    if (this.virtualResizeFrame) {
      window.cancelAnimationFrame(this.virtualResizeFrame);
    }
  },
  methods: {
    ...mapMutations(['updateModal']),
    ...mapActions(['nextTrack', 'showToast', 'likeATrack']),
    requestVirtualRefresh() {
      if (this.virtualResizeFrame) return;
      this.virtualResizeFrame = window.requestAnimationFrame(() => {
        this.virtualResizeFrame = null;
        this.refreshVirtualList();
      });
    },
    refreshVirtualList() {
      const el = this.$refs.virtualScroller;
      if (!el) return;
      this.virtualViewportHeight = el.clientHeight;
      this.virtualScrollTop = el.scrollTop;
    },
    handleVirtualScroll() {
      const el = this.$refs.virtualScroller;
      if (!el) return;
      this.virtualScrollTop = el.scrollTop;
      this.$emit('virtual-scroll', {
        scrollTop: el.scrollTop,
        scrollHeight: el.scrollHeight,
        clientHeight: el.clientHeight,
      });
    },
    getVirtualOffset() {
      const el = this.$refs.virtualScroller;
      return el ? el.scrollTop : this.virtualScrollTop;
    },
    scrollToVirtualOffset(offset = 0) {
      const el = this.$refs.virtualScroller;
      if (!el) return;
      el.scrollTop = Math.min(
        Math.max(Number(offset) || 0, 0),
        this.virtualTotalHeight
      );
      this.handleVirtualScroll();
    },
    openMenu(e, track, index = -1) {
      this.rightClickedTrack = track;
      this.rightClickedTrackIndex = index;
      this.resetDownloadQualityMenu();
      this.$refs.menu.openMenu(e);
      this.loadDownloadQualities();
    },
    closeMenu() {
      this.rightClickedTrack = {
        id: 0,
        name: '',
        ar: [{ name: '' }],
        al: { picUrl: '' },
      };
      this.rightClickedTrackIndex = -1;
      this.resetDownloadQualityMenu();
    },
    playThisList(trackID) {
      if (this.dbclickTrackFunc === 'default') {
        this.playThisListDefault(trackID);
      } else if (this.dbclickTrackFunc === 'none') {
        // do nothing
      } else if (this.dbclickTrackFunc === 'playTrackOnListByID') {
        this.player.playTrackOnListByID(trackID);
      } else if (this.dbclickTrackFunc === 'playPlaylistByID') {
        this.player.playPlaylistByID(this.id, trackID);
      } else if (this.dbclickTrackFunc === 'playAList') {
        let trackIDs = this.tracks.map(t => t.id || t.songId);
        this.player.replacePlaylist(trackIDs, this.id, 'artist', trackID);
      } else if (this.dbclickTrackFunc === 'dailyTracks') {
        let trackIDs = this.tracks.map(t => t.id);
        this.player.replacePlaylist(trackIDs, '/daily/songs', 'url', trackID);
      } else if (this.dbclickTrackFunc === 'playCloudDisk') {
        let trackIDs = this.tracks.map(t => t.id || t.songId);
        this.player.replacePlaylist(trackIDs, this.id, 'cloudDisk', trackID);
      }
    },
    playThisListDefault(trackID) {
      if (this.type === 'playlist') {
        this.player.playPlaylistByID(this.id, trackID);
      } else if (this.type === 'album') {
        this.player.playAlbumByID(this.id, trackID);
      } else if (this.type === 'tracklist') {
        let trackIDs = this.tracks.map(t => t.id);
        this.player.replacePlaylist(trackIDs, this.id, 'artist', trackID);
      }
    },
    play() {
      this.player.addTrackToPlayNext(this.rightClickedTrack.id, true);
    },
    addToQueue() {
      this.player.addTrackToPlayNext(this.rightClickedTrack.id);
    },
    downloadTrack() {
      const trackID =
        this.rightClickedTrack.id || this.rightClickedTrack.songId;
      if (!trackID) {
        this.showToast('无法下载：缺少歌曲 ID');
        return;
      }
      const requestedLevel = normalizeNeteaseUrlQuality(
        this.$store.state.settings?.musicQuality || '320000'
      );
      getSongQualityAvailability(trackID, { level: requestedLevel })
        .then(result => {
          const qualityProfiles = Array.isArray(result?.quality_profiles)
            ? result.quality_profiles
            : [];
          const qualityMap = result?.qualityMap || result?.quality_map || {};
          const requestedProfile =
            qualityMap[requestedLevel] ||
            qualityProfiles.find(item => item.level === requestedLevel);
          const fallbackLevel =
            result?.fallback_level ||
            result?.fallbackLevel ||
            result?.best_available_level ||
            result?.available_levels?.[0] ||
            result?.availableLevels?.[0] ||
            qualityProfiles.find(item => item.available)?.level ||
            'standard';
          const quality =
            requestedProfile && requestedProfile.available === false
              ? fallbackLevel
              : requestedLevel;
          if (quality !== requestedLevel) {
            const reason =
              requestedProfile?.reason ||
              requestedProfile?.message ||
              result?.message ||
              '当前音质不可用，已切换到可用档位';
            this.showToast(reason);
          }
          return createDownloadTask(trackID, quality);
        })
        .then(result => {
          this.showToast(
            result.message ||
              result.status ||
              `已加入下载队列：${this.rightClickedTrack.name || trackID}`
          );
        })
        .catch(error => {
          this.showToast(`下载任务创建失败：${error?.message || error}`);
        });
    },
    resetDownloadQualityMenu() {
      this.qualityAvailabilityToken += 1;
      this.qualityMenuLoading = false;
      this.qualityMenuError = '';
      this.qualityMenuHint = '';
      this.qualityDownloadProfiles = [];
      this.qualitySubmenuOpen = false;
    },
    openDownloadQualityMenu() {
      this.qualitySubmenuOpen = true;
      this.loadDownloadQualities();
    },
    focusFirstQualityOption() {
      this.$nextTick(() => {
        this.$refs.qualitySubmenu
          ?.querySelector('.quality-download-item')
          ?.focus();
      });
    },
    loadDownloadQualities() {
      const trackID =
        this.rightClickedTrack.id || this.rightClickedTrack.songId;
      if (
        !trackID ||
        this.qualityMenuLoading ||
        this.qualityDownloadProfiles.length > 0
      ) {
        return;
      }

      const token = this.qualityAvailabilityToken + 1;
      this.qualityAvailabilityToken = token;
      this.qualityMenuLoading = true;
      this.qualityMenuError = '';
      this.qualityMenuHint = '';

      getSongQualityAvailability(trackID, {
        level: normalizeNeteaseUrlQuality(
          this.$store.state.settings?.musicQuality || '320000'
        ),
      })
        .then(result => {
          if (token !== this.qualityAvailabilityToken) return;
          const profiles = Array.isArray(result?.quality_profiles)
            ? result.quality_profiles
            : [];
          this.qualityDownloadProfiles = profiles.filter(
            profile => profile && profile.available
          );
          const unavailableCount =
            result?.summary?.unavailable_count ||
            result?.unavailable_levels?.length ||
            result?.unavailableLevels?.length ||
            0;
          this.qualityMenuHint =
            unavailableCount > 0 ? result?.error || result?.message || '' : '';
        })
        .catch(error => {
          if (token !== this.qualityAvailabilityToken) return;
          this.qualityMenuError = `音质检测失败：${error?.message || error}`;
        })
        .finally(() => {
          if (token === this.qualityAvailabilityToken) {
            this.qualityMenuLoading = false;
          }
        });
    },
    downloadTrackByQuality(profile) {
      const trackID =
        this.rightClickedTrack.id || this.rightClickedTrack.songId;
      const trackName = this.rightClickedTrack.name || trackID;
      const level = profile?.level;
      if (!trackID || !level) {
        this.showToast('无法下载：缺少歌曲 ID 或音质参数');
        return;
      }

      this.$refs.menu.closeMenu();
      createDownloadTask(trackID, level)
        .then(result => {
          this.showToast(
            result.message || result.status || `已加入下载队列：${trackName}`
          );
        })
        .catch(error => {
          this.showToast(`下载任务创建失败：${error?.message || error}`);
        });
    },
    like() {
      this.likeATrack(this.rightClickedTrack.id);
    },
    addTrackToPlaylist() {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      this.updateModal({
        modalName: 'addTrackToPlaylistModal',
        key: 'show',
        value: true,
      });
      this.updateModal({
        modalName: 'addTrackToPlaylistModal',
        key: 'selectedTrackID',
        value: this.rightClickedTrack.id,
      });
    },
    removeTrackFromPlaylist() {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      if (confirm(`确定要从歌单删除 ${this.rightClickedTrack.name}？`)) {
        let trackID = this.rightClickedTrack.id;
        addOrRemoveTrackFromPlaylist({
          op: 'del',
          pid: this.id,
          tracks: trackID,
        }).then(data => {
          this.showToast(
            data.body.code === 200
              ? locale.t('toast.removedFromPlaylist')
              : data.body.message
          );
          this.$parent.removeTrack(trackID);
        });
      }
    },
    copyLink() {
      this.showToast('复制已禁用');
    },
    removeTrackFromQueue() {
      this.$store.state.player.removeTrackFromQueue(
        this.rightClickedTrackIndex
      );
    },
    removeTrackFromCloudDisk() {
      if (confirm(`确定要从云盘删除 ${this.rightClickedTrack.songName}？`)) {
        let trackID = this.rightClickedTrack.songId;
        cloudDiskTrackDelete(trackID).then(data => {
          this.showToast(
            data.code === 200 ? '已将此歌曲从云盘删除' : data.message
          );
          let newCloudDisk = this.liked.cloudDisk.filter(
            t => t.songId !== trackID
          );
          this.$store.commit('updateLikedXXX', {
            name: 'cloudDisk',
            data: newCloudDisk,
          });
        });
      }
    },
  },
};
</script>

<style lang="scss" scoped>
.quality-menu-item {
  width: 100%;
  border: 0;
  text-align: left;
  font: inherit;
  background: transparent;
  justify-content: space-between;
  overflow: visible;
}

.quality-menu-arrow {
  margin-left: auto;
  color: rgba(201, 209, 217, 0.58);
  font-size: 18px;
  line-height: 1;
}

.quality-submenu {
  max-height: calc(100vh - 96px);
  overflow: auto;
}

:global(.quality-download-popper.el-popover) {
  --el-popover-bg-color: var(--color-body-bg);
  --el-popover-border-color: var(--color-secondary-bg-for-transparent);
  --el-popover-border-radius: 8px;
  --el-popover-padding: 6px;
  --el-popover-padding-large: 6px;
  max-width: calc(100vw - 16px);
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.24);
  backdrop-filter: saturate(180%) blur(18px);
}

.quality-download-item {
  position: relative;
  width: 100%;
  border: 0;
  border-radius: 6px;
  min-height: 36px;
  padding: 10px 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  background: transparent;
  color: var(--color-text);
  font-family: inherit;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.35;
  text-align: left;
  cursor: default;
  transition: background 180ms ease, transform 220ms ease;

  &:hover,
  &:focus {
    background: var(--color-secondary-bg-for-transparent);
    outline: none;
    transform: translateX(2px);
  }

  &::before {
    content: '';
    position: absolute;
    top: 5px;
    bottom: 5px;
    left: -6px;
    width: 4px;
    border-radius: 5px;
    background: var(--color-primary);
    opacity: 0;
    transition: opacity 180ms ease;
  }

  &:hover::before,
  &:focus::before {
    opacity: 1;
  }
}

.quality-download-name {
  min-width: 0;
  flex: 1;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.25;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quality-download-meta {
  flex: 0 0 auto;
  max-width: 74px;
  color: var(--color-text);
  opacity: 0.68;
  font-size: 12px;
  line-height: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quality-submenu-state,
.quality-submenu-hint {
  padding: 9px 10px;
  color: #7d8590;
  font-size: 12px;
  line-height: 1.45;
}

.quality-submenu-state.error {
  color: var(--color-error);
}

.quality-submenu-hint {
  margin-top: 4px;
  border-top: 1px solid var(--color-secondary-bg-for-transparent);
}

.track-list-virtual {
  min-height: 260px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: none;
}

.track-list-virtual::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.track-list-virtual::-webkit-scrollbar-track {
  background: transparent;
}

.track-list-virtual::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
}

.track-list-virtual-spacer {
  position: relative;
  min-width: 0;
}

.track-list-virtual-window {
  position: absolute;
  top: 0;
  right: 0;
  left: 0;
  min-width: 0;
  will-change: transform;
}
</style>
