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
      <div
        v-show="type !== 'cloudDisk'"
        class="item quality-menu-item"
        :class="{ active: qualitySubmenuOpen }"
        @mouseenter="openDownloadQualityMenu"
        @focus="openDownloadQualityMenu"
        @click.stop
      >
        <span>以该音质下载</span>
        <span class="quality-menu-arrow">›</span>
        <div
          ref="qualitySubmenu"
          class="quality-submenu"
          role="menu"
          :style="qualitySubmenuStyle"
          @mousedown.stop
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
      </div>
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
      qualitySubmenuAnchorRect: null,
      qualitySubmenuStyle: {},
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
      this.qualitySubmenuAnchorRect = null;
      this.qualitySubmenuStyle = {};
    },
    openDownloadQualityMenu(event) {
      this.qualitySubmenuOpen = true;
      this.qualitySubmenuAnchorRect =
        event?.currentTarget?.getBoundingClientRect?.() || null;
      this.updateDownloadQualityMenuPosition();
      this.loadDownloadQualities();
    },
    updateDownloadQualityMenuPosition() {
      const rect = this.qualitySubmenuAnchorRect;
      if (!rect) return;

      const gap = 4;
      const padding = 8;
      const width = 214;
      const playerOffset = this.player.enabled ? 72 : 8;
      const estimatedRows = Math.max(this.qualityDownloadProfiles.length, 1);
      const stateHeight =
        this.qualityMenuError || this.qualityMenuLoading ? 42 : 0;
      const hintHeight = this.qualityMenuHint ? 40 : 0;
      const estimatedHeight =
        12 + Math.max(stateHeight, estimatedRows * 42) + hintHeight;
      const measuredHeight =
        this.$refs.qualitySubmenu?.getBoundingClientRect?.().height || 0;
      const height = Math.max(measuredHeight, estimatedHeight);
      const viewportBottom = window.innerHeight - playerOffset;
      const opensLeft = rect.right + gap + width > window.innerWidth - padding;
      const left = opensLeft
        ? Math.max(padding, rect.left - width - gap)
        : Math.min(rect.right + gap, window.innerWidth - width - padding);
      const top = Math.max(
        padding,
        Math.min(rect.top - 6, viewportBottom - height)
      );

      this.qualitySubmenuStyle = {
        top: `${top}px`,
        left: `${left}px`,
        width: `${width}px`,
      };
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
          this.$nextTick(this.updateDownloadQualityMenuPosition);
        })
        .catch(error => {
          if (token !== this.qualityAvailabilityToken) return;
          this.qualityMenuError = `音质检测失败：${error?.message || error}`;
          this.$nextTick(this.updateDownloadQualityMenuPosition);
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
  justify-content: space-between;
  overflow: visible;

  &.active {
    .quality-submenu {
      opacity: 1;
      pointer-events: auto;
      transform: translateY(0) scale(1);
    }
  }
}

.quality-menu-arrow {
  margin-left: auto;
  color: rgba(201, 209, 217, 0.58);
  font-size: 18px;
  line-height: 1;
}

.quality-submenu {
  position: fixed;
  overflow: visible;
  padding: 6px;
  border: 1px solid rgba(125, 133, 144, 0.16);
  border-radius: 8px;
  background: #0d1117;
  box-shadow: 0 18px 52px rgba(0, 0, 0, 0.34);
  opacity: 0;
  pointer-events: none;
  transform: translateY(-4px) scale(0.98);
  transform-origin: top center;
  transition: opacity 160ms ease-out, transform 160ms ease-out;
  z-index: 1001;

  &::before {
    content: '';
    position: absolute;
    top: -8px;
    right: -8px;
    bottom: -8px;
    left: -8px;
    z-index: -1;
  }
}

.quality-download-item {
  position: relative;
  width: 100%;
  border: 0;
  border-radius: 6px;
  padding: 10px 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  background: transparent;
  color: #ffffff;
  text-align: left;
  cursor: default;
  transition: background 180ms ease, transform 220ms ease;

  &:hover,
  &:focus {
    background: #21262c;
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
    background: #2f81f7;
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
  color: #7d8590;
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
  color: #ff9b9b;
}

.quality-submenu-hint {
  margin-top: 4px;
  border-top: 1px solid rgba(125, 133, 144, 0.14);
}

.track-list-virtual {
  min-height: 260px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(255, 255, 255, 0.18) transparent;
}

.track-list-virtual::-webkit-scrollbar {
  width: 6px;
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
