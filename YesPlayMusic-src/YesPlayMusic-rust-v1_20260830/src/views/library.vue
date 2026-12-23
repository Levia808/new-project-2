<template>
  <div v-show="show" ref="library" class="library-page">
    <div v-if="!hasLibraryProfile" class="library-unavailable">
      <h1>音乐库暂不可用</h1>
      <p>
        当前没有拿到网易云账号资料，无法读取音乐库内容。会员解析和下载功能仍可继续使用。
      </p>
      <div class="actions">
        <button type="button" @click="$router.push({ path: '/settings' })">
          检查账号登录
        </button>
        <button type="button" @click="$router.push({ path: '/downloads' })">
          前往下载
        </button>
      </div>
    </div>

    <main v-else class="library-workspace">
      <aside class="library-rail" aria-label="音乐库分类">
        <h1 class="rail-title">
          <svg-icon icon-class="fm" />
          音乐库
        </h1>
        <div class="rail-group">
          <p class="rail-label">收藏内容</p>
          <button
            v-for="option in filterOptions"
            :key="option.type"
            class="rail-item"
            :class="{ active: flowType === option.type }"
            type="button"
            :aria-label="`${option.label}，${option.count} 项`"
            :aria-current="flowType === option.type ? 'true' : null"
            @click="selectFlowType(option.type)"
          >
            <svg-icon :icon-class="sidebarSwitchIcon(option.type)" />
            <strong>{{ option.label }}</strong>
            <span class="rail-count">{{ option.count }}</span>
          </button>
        </div>
        <div class="rail-status">
          <div class="rail-mode-switch" aria-label="音乐库模式">
            <label
              class="switch"
              :class="{ 'is-coverflow': libraryMode === 'coverflow' }"
              title="common ui / cover flow"
            >
              <input
                type="checkbox"
                :checked="libraryMode === 'coverflow'"
                aria-label="common ui / cover flow"
                @change="toggleLibraryMode($event.target.checked)"
              />
              <span>common ui</span>
              <span>cover flow</span>
            </label>
          </div>
          <div class="rail-status-row">
            <span>全部项目</span>
            <strong>{{ activeItems.length }}</strong>
          </div>
          <div class="rail-status-row">
            <span>当前视图</span>
            <strong>{{ viewMode === 'grid' ? '网格' : '列表' }}</strong>
          </div>
        </div>
      </aside>

      <section
        ref="libraryContent"
        class="library-content"
        :class="{ 'is-list-layout': libraryMode === 'grid' && viewMode === 'list' }"
        @scroll.passive="handleLibraryScroll"
      >
        <div class="content-head">
          <div>
            <h2>{{ activeFilterLabel }}</h2>
            <p>{{ activeFilterDescription }}</p>
          </div>
          <div class="content-tools">
            <label class="library-search">
              <svg-icon icon-class="search" />
              <input
                v-model.trim="searchKeyword"
                type="search"
                placeholder="搜索音乐库"
                autocomplete="off"
                aria-label="搜索音乐库"
              />
            </label>
            <el-select
              v-model="sortMode"
              class="sort-select"
              size="large"
              aria-label="排序方式"
              popper-class="library-sort-popper"
              :teleported="true"
            >
              <el-option label="最近添加" value="recent" />
              <el-option label="名称" value="name" />
              <el-option label="艺人" value="artist" />
            </el-select>
            <div class="view-switch" aria-label="视图切换">
              <button
                class="icon-button"
                :class="{ active: viewMode === 'grid' }"
                type="button"
                title="网格视图"
                aria-label="网格视图"
                :aria-pressed="viewMode === 'grid' ? 'true' : 'false'"
                @click="viewMode = 'grid'"
              >
                <svg-icon icon-class="fm" />
              </button>
              <button
                class="icon-button"
                :class="{ active: viewMode === 'list' }"
                type="button"
                title="列表视图"
                aria-label="列表视图"
                :aria-pressed="viewMode === 'list' ? 'true' : 'false'"
                @click="viewMode = 'list'"
              >
                <svg-icon icon-class="list" />
              </button>
            </div>
          </div>
        </div>

        <div class="library-mode-stack">
          <transition name="library-mode">
            <div
              v-if="libraryMode === 'grid'"
              key="common-ui"
              class="library-mode-panel library-common-ui-mode"
            >
        <div class="summary-strip" aria-label="音乐库摘要">
          <div
            v-for="option in filterOptions"
            :key="`summary-${option.type}`"
            class="summary-item"
          >
            <span>{{ option.label }}</span>
            <strong>{{ option.count }}</strong>
          </div>
        </div>

        <div class="section-heading">
          <h3>{{ searchKeyword ? '搜索结果' : '最近收藏' }}</h3>
          <button
            class="play-all-button"
            type="button"
            :disabled="filteredItems.length === 0"
            @click="playAll"
          >
            <svg-icon icon-class="play" />
            播放全部
          </button>
        </div>

        <TrackList
          v-if="showTrackListView"
          ref="trackList"
          class="library-track-list"
          :id="data.likedSongPlaylistID"
          :tracks="filteredTrackListTracks"
          type="playlist"
          item-key="id"
          :virtual="shouldVirtualizeTrackList"
          :virtual-height="libraryVirtualHeight"
          :virtual-initial-offset="currentVirtualOffset"
          :virtual-item-size="64"
          :virtual-keeps="64"
          @virtual-scroll="handleVirtualListScroll"
        />

        <VirtualList
          v-else-if="useVirtualLibraryItems"
          ref="libraryItemsVirtual"
          class="library-items"
          :class="[`is-${viewMode}`, 'is-virtualized']"
          :items="virtualLibraryRows"
          :item-size="libraryVirtualRowSize"
          :keeps="libraryVirtualKeeps"
          :height="libraryVirtualHeight"
          :initial-offset="currentVirtualOffset"
          @scroll="handleVirtualListScroll"
        >
          <template #default="{ item: row }">
            <div
              class="library-virtual-row"
              :class="`is-${viewMode}`"
              :style="libraryGridStyle"
            >
          <article
            v-for="item in row.items"
            :key="item.key"
            :data-library-key="item.key"
            class="library-card"
            :class="`is-${item.type}`"
            tabindex="0"
            @dblclick="activateItem(item)"
            @keydown.enter.prevent="activateItem(item)"
          >
            <div class="card-cover-wrap" @click="activateItem(item)">
              <ProgressiveImage
                v-if="item.cover"
                class="card-cover"
                :src="coverImageSrc(item, 640)"
                :alt="item.title"
                img-class="card-cover-image"
                loader-variant="img-fx"
                loading="lazy"
                :image-style="{
                  width: '100%',
                  height: '100%',
                  borderRadius: 'inherit',
                }"
                :keep-preview-fallback="true"
              />
              <div v-else class="card-cover-missing" aria-hidden="true">
                <svg-icon :icon-class="sidebarSwitchIcon(flowType)" />
              </div>
              <button
                class="card-play icon-button"
                type="button"
                :title="`播放${item.title}`"
                :aria-label="`播放${item.title}`"
                @click.stop="playItem(item)"
              >
                <svg-icon icon-class="play" />
              </button>
            </div>

            <div class="card-meta">
              <strong class="card-title" :title="item.title">{{
                item.title
              }}</strong>
              <span class="card-subtitle" :title="item.meta">{{
                item.meta
              }}</span>
              <div class="card-actions">
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  :class="{ active: isLikedTrack(item.track) }"
                  :title="isLikedTrack(item.track) ? '取消喜欢' : '喜欢'"
                  :aria-label="isLikedTrack(item.track) ? '取消喜欢' : '喜欢'"
                  @click.stop="toggleLike(item.track)"
                >
                  <svg-icon
                    :icon-class="isLikedTrack(item.track) ? 'heart-solid' : 'heart'"
                  />
                </button>
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  title="加入播放队列"
                  aria-label="加入播放队列"
                  @click.stop="queueItem(item)"
                >
                  <svg-icon icon-class="list" />
                </button>
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  title="加入歌单"
                  aria-label="加入歌单"
                  @click.stop="addTrackToPlaylist(item.track)"
                >
                  <svg-icon icon-class="plus" />
                </button>
                <button
                  class="icon-button"
                  type="button"
                  title="更多操作"
                  aria-label="更多操作"
                  @click.stop="openItemMenu($event, item)"
                >
                  <svg-icon icon-class="more" />
                </button>
              </div>
            </div>
          </article>
            </div>
          </template>
        </VirtualList>

        <div
          v-else-if="filteredItems.length > 0"
          class="library-items"
          :class="`is-${viewMode}`"
          :style="libraryGridStyle"
        >
          <article
            v-for="item in filteredItems"
            :key="item.key"
            :data-library-key="item.key"
            class="library-card"
            :class="`is-${item.type}`"
            tabindex="0"
            @dblclick="activateItem(item)"
            @keydown.enter.prevent="activateItem(item)"
          >
            <div class="card-cover-wrap" @click="activateItem(item)">
              <ProgressiveImage
                v-if="item.cover"
                class="card-cover"
                :src="coverImageSrc(item, 640)"
                :alt="item.title"
                img-class="card-cover-image"
                loader-variant="mosaic"
                loading="lazy"
                :image-style="{
                  width: '100%',
                  height: '100%',
                  borderRadius: 'inherit',
                }"
                :keep-preview-fallback="true"
              />
              <div v-else class="card-cover-missing" aria-hidden="true">
                <svg-icon :icon-class="sidebarSwitchIcon(flowType)" />
              </div>
              <button
                class="card-play icon-button"
                type="button"
                :title="`鎾斁${item.title}`"
                :aria-label="`鎾斁${item.title}`"
                @click.stop="playItem(item)"
              >
                <svg-icon icon-class="play" />
              </button>
            </div>

            <div class="card-meta">
              <strong class="card-title" :title="item.title">{{
                item.title
              }}</strong>
              <span class="card-subtitle" :title="item.meta">{{
                item.meta
              }}</span>
              <div class="card-actions">
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  :class="{ active: isLikedTrack(item.track) }"
                  :title="isLikedTrack(item.track) ? '鍙栨秷鍠滄' : '鍠滄'"
                  :aria-label="isLikedTrack(item.track) ? '鍙栨秷鍠滄' : '鍠滄'"
                  @click.stop="toggleLike(item.track)"
                >
                  <svg-icon
                    :icon-class="isLikedTrack(item.track) ? 'heart-solid' : 'heart'"
                  />
                </button>
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  title="鍔犲叆鎾斁闃熷垪"
                  aria-label="鍔犲叆鎾斁闃熷垪"
                  @click.stop="queueItem(item)"
                >
                  <svg-icon icon-class="list" />
                </button>
                <button
                  v-if="item.type === 'track'"
                  class="icon-button"
                  type="button"
                  title="鍔犲叆姝屽崟"
                  aria-label="鍔犲叆姝屽崟"
                  @click.stop="addTrackToPlaylist(item.track)"
                >
                  <svg-icon icon-class="plus" />
                </button>
                <button
                  class="icon-button"
                  type="button"
                  title="鏇村鎿嶄綔"
                  aria-label="鏇村鎿嶄綔"
                  @click.stop="openItemMenu($event, item)"
                >
                  <svg-icon icon-class="more" />
                </button>
              </div>
            </div>
          </article>
        </div>

        <div
          v-else-if="flowType === 'likedTracks' && liked.songsWithDetailsLoading"
          class="load-more-state load-more-state--loading"
        >
          <span class="load-more-state__pulse" aria-hidden="true"></span>
          <span>正在加载红心单曲</span>
        </div>

        <div v-else class="empty-state">
          <strong>{{ searchKeyword ? '没有匹配的音乐库项目' : activeFilterLabel }}</strong>
          <span>{{
            searchKeyword ? '试试其他关键词' : '这里还没有可展示的收藏内容'
          }}</span>
        </div>

        <div
          v-if="
            filteredItems.length > 0 &&
            liked.songsWithDetailsLoading &&
            flowType === 'likedTracks'
          "
          class="load-more-state load-more-state--loading"
        >
          <span class="load-more-state__pulse" aria-hidden="true"></span>
          <span>正在加载更多红心单曲</span>
        </div>
        <div
          v-else-if="flowType === 'likedTracks' && !liked.songsWithDetailsFinished"
          class="load-more-state load-more-state--hint"
        >
          <span>向下滑动加载更多</span>
          <span class="load-more-state__cue" aria-hidden="true"></span>
        </div>
            </div>

        <section
          v-else
          key="cover-flow"
          class="library-coverflow-mode library-mode-panel"
          :class="{ 'is-coverflow-moving': coverFlowAnimating }"
          aria-label="音乐库 Cover Flow"
          tabindex="0"
          @wheel.prevent="onCoverFlowWheel"
          @keydown.left.prevent="stepCoverFlow(-1)"
          @keydown.right.prevent="stepCoverFlow(1)"
        >
          <div v-if="filteredItems.length > 0" class="coverflow-stage">
            <button
              class="coverflow-step coverflow-step-prev"
              type="button"
              title="上一项"
              aria-label="上一项"
              :disabled="coverFlowIndex <= 0"
              @click="stepCoverFlow(-1)"
            >
              <svg-icon icon-class="arrow-left" />
            </button>
            <div class="coverflow-strip">
              <article
                v-for="entry in visibleCoverFlowItems"
                :key="entry.item.key"
                class="coverflow-card"
                :class="{ 'is-active': entry.index === coverFlowIndex }"
                :style="coverFlowCardStyle(entry.offset)"
                tabindex="0"
                @click="selectCoverFlowIndex(entry.index)"
                @keydown.enter.prevent="selectCoverFlowIndex(entry.index)"
              >
                <div class="coverflow-cover" @dblclick.stop="activateItem(entry.item)">
                  <ProgressiveImage
                    v-if="entry.item.cover"
                    class="coverflow-image"
                    :src="coverImageSrc(entry.item, 640)"
                    :alt="entry.item.title"
                    img-class="coverflow-image-tag"
                    loader-variant="mosaic"
                    :loading="Math.abs(entry.offset) <= 1.2 ? 'eager' : 'lazy'"
                    :image-style="{
                      width: '100%',
                      height: '100%',
                      borderRadius: 'inherit',
                    }"
                    :keep-preview-fallback="true"
                  />
                  <div v-else class="coverflow-missing" aria-hidden="true">
                    <svg-icon :icon-class="sidebarSwitchIcon(flowType)" />
                  </div>
                  <button
                    v-if="entry.index === coverFlowIndex"
                    class="coverflow-play icon-button"
                    type="button"
                    title="播放"
                    aria-label="播放"
                    @click.stop="playItem(entry.item)"
                  >
                    <svg-icon icon-class="play" />
                  </button>
                </div>
              </article>
            </div>
            <button
              class="coverflow-step coverflow-step-next"
              type="button"
              title="下一项"
              aria-label="下一项"
              :disabled="coverFlowIndex >= filteredItems.length - 1"
              @click="stepCoverFlow(1)"
            >
              <svg-icon icon-class="arrow-right" />
            </button>
          </div>

          <div v-if="currentCoverFlowItem" class="coverflow-info">
            <strong>{{ currentCoverFlowItem.title }}</strong>
            <span>{{ currentCoverFlowItem.meta }}</span>
            <div class="coverflow-actions">
              <button type="button" title="播放" aria-label="播放" @click="playItem(currentCoverFlowItem)">
                <svg-icon icon-class="play" />
              </button>
              <button type="button" title="加入播放队列" aria-label="加入播放队列" @click="queueItem(currentCoverFlowItem)">
                <svg-icon icon-class="list" />
              </button>
              <button
                v-if="currentCoverFlowItem.type === 'track'"
                type="button"
                title="加入歌单"
                aria-label="加入歌单"
                @click="addTrackToPlaylist(currentCoverFlowItem.track)"
              >
                <svg-icon icon-class="plus" />
              </button>
              <button type="button" title="打开详情" aria-label="打开详情" @click="openItem(currentCoverFlowItem)">
                <svg-icon icon-class="more" />
              </button>
            </div>
          </div>

          <div v-else class="empty-state">
            <strong>{{ activeFilterLabel }}</strong>
            <span>这里还没有可展示的收藏内容</span>
          </div>
        </section>
          </transition>
        </div>
      </section>
    </main>

    <ContextMenu ref="itemMenu">
      <div class="item" @click="playSelectedItem">播放</div>
      <div class="item" @click="queueSelectedItem">加入播放队列</div>
      <div
        v-if="selectedItem && selectedItem.type === 'track'"
        class="item"
        @click="toggleSelectedLike"
      >
        {{ selectedItem && isLikedTrack(selectedItem.track) ? '取消喜欢' : '喜欢' }}
      </div>
      <div
        v-if="selectedItem && selectedItem.type === 'track'"
        class="item"
        @click="addTrackToPlaylist(selectedItem.track)"
      >
        加入歌单
      </div>
      <div
        v-if="selectedItem && selectedItem.type !== 'track'"
        class="item"
        @click="openSelectedItem"
      >
        打开详情
      </div>
    </ContextMenu>
  </div>
</template>

<script>
import { mapActions, mapMutations, mapState } from 'vuex';
import { ElOption, ElSelect } from 'element-plus';
import 'element-plus/es/components/select/style/css';
import NProgress from 'nprogress';
import {
  isAccountLoggedIn,
  setNeteaseUrlLoginState,
} from '@/utils/auth';
import { getNeteaseUrlLoginStatus } from '@/api/neteaseUrl';
import { getAlbum } from '@/api/album';
import { getPlaylistDetail } from '@/api/playlist';
import { getTrackDetail } from '@/api/track';
import { resizeImageUrl } from '@/utils/image';
import ProgressiveImage from '@/components/ProgressiveImage.vue';
import ContextMenu from '@/components/ContextMenu.vue';
import TrackList from '@/components/TrackList.vue';
import VirtualList from '@/components/VirtualList.vue';
import { dailyTask } from '@/utils/common';
import { filterRecentItems } from '@/utils/libraryPerf';

const FLOW_FILTER_TYPES = {
  likedTracks: {
    label: '红心单曲',
    description: '按最近喜欢的顺序浏览你的音乐收藏',
  },
  likedAlbums: {
    label: '收藏专辑',
    description: '集中查看你收藏过的专辑',
  },
  likedPlaylists: {
    label: '收藏歌单',
    description: '集中查看你保存到音乐库的歌单',
  },
};

const RADAR_MASK_VARIANTS = [
  'radar-style-dither',
  'radar-style-terminal',
  'radar-style-aurora',
  'radar-style-pixelsnow',
  'radar-style-plasma',
];

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export default {
  name: 'Library',
  components: {
    ElOption,
    ElSelect,
    ProgressiveImage,
    ContextMenu,
    TrackList,
    VirtualList,
  },
  data() {
    return {
      show: false,
      flowType: 'likedTracks',
      libraryMode: 'grid',
      viewMode: 'grid',
      sortMode: 'recent',
      searchKeyword: '',
      selectedItem: null,
      coverFlowIndex: 0,
      coverFlowPosition: 0,
      coverFlowVelocity: 0,
      coverFlowTargetIndex: null,
      coverFlowFrame: null,
      coverFlowLastFrameTime: 0,
      coverFlowAnimating: false,
      likedSongLoadPromise: null,
      libraryDataPromise: null,
      libraryDataLoaded: false,
      libraryBackgroundLoadPromise: null,
      libraryBackgroundDataLoaded: false,
      scrollFrame: null,
      virtualScrollFrame: null,
      restorePositionFrame: null,
      libraryGridResizeFrame: null,
      libraryCardAnimations: [],
      libraryPositionMemory: {},
      libraryGridColumnCount: 4,
    };
  },
  computed: {
    ...mapState(['data', 'liked', 'player']),
    hasLibraryProfile() {
      return Boolean(this.data.user && this.data.user.userId);
    },
    likedTrackItems() {
      return (this.liked.songsWithDetails || []).map((track, index) => {
        const album = track.al || track.album || {};
        const artist = this.formatArtists(track.ar || track.artists);
        return {
          key: `track-${track.id}`,
          id: track.id,
          type: 'track',
          order: index,
          title: track.name || '未命名单曲',
          meta: [artist, album.name].filter(Boolean).join(' · '),
          artist,
          cover: album.picUrl || album.coverImgUrl || '',
          date: track.publishTime || track.album?.publishTime || 0,
          track,
        };
      });
    },
    likedAlbumItems() {
      return (this.liked.albums || []).map((album, index) => {
        const artist = this.formatArtists(album.artists || [album.artist]);
        return {
          key: `album-${album.id}`,
          id: album.id,
          type: 'album',
          order: index,
          title: album.name || '未命名专辑',
          meta: [artist, album.size ? `${album.size} 首` : '', this.formatYear(album.publishTime)]
            .filter(Boolean)
            .join(' · '),
          artist,
          cover: album.picUrl || album.coverImgUrl || '',
          date: album.publishTime || 0,
          source: album,
        };
      });
    },
    likedPlaylistItems() {
      const userId = this.data.user && this.data.user.userId;
      return (this.liked.playlists || [])
        .slice(1)
        .filter(playlist => (playlist.creator || {}).userId !== userId)
        .map((playlist, index) => ({
          key: `playlist-${playlist.id}`,
          id: playlist.id,
          type: 'playlist',
          order: index,
          title: playlist.name || '未命名歌单',
          meta: [
            playlist.creator && playlist.creator.nickname,
            playlist.trackCount ? `${playlist.trackCount} 首` : '',
          ]
            .filter(Boolean)
            .join(' · '),
          artist: playlist.creator && playlist.creator.nickname,
          cover: playlist.coverImgUrl || playlist.picUrl || '',
          date: playlist.updateTime || 0,
          source: playlist,
        }));
    },
    filterOptions() {
      return Object.keys(FLOW_FILTER_TYPES).map(type => ({
        type,
        label: FLOW_FILTER_TYPES[type].label,
        count:
          type === 'likedAlbums'
            ? this.likedAlbumItems.length
            : type === 'likedPlaylists'
            ? this.likedPlaylistItems.length
            : (this.liked.songs || []).length || this.likedTrackItems.length,
      }));
    },
    activeFilterLabel() {
      return FLOW_FILTER_TYPES[this.flowType].label;
    },
    activeFilterDescription() {
      return FLOW_FILTER_TYPES[this.flowType].description;
    },
    activeItems() {
      if (this.flowType === 'likedAlbums') return this.likedAlbumItems;
      if (this.flowType === 'likedPlaylists') return this.likedPlaylistItems;
      return this.likedTrackItems;
    },
    showTrackListView() {
      return (
        this.libraryMode === 'grid' &&
        this.viewMode === 'list' &&
        this.flowType === 'likedTracks' &&
        this.filteredTrackListTracks.length > 0
      );
    },
    filteredTrackListTracks() {
      if (this.flowType !== 'likedTracks') return [];
      return this.filteredItems.map(item => item.track).filter(Boolean);
    },
    shouldVirtualizeTrackList() {
      return this.filteredTrackListTracks.length > 120;
    },
    useVirtualLibraryItems() {
      return (
        this.libraryMode === 'grid' &&
        this.viewMode === 'list' &&
        this.flowType !== 'likedTracks' &&
        this.filteredItems.length > 120
      );
    },
    libraryVirtualColumnCount() {
      return this.viewMode === 'grid' ? this.libraryGridColumnCount : 1;
    },
    virtualLibraryRows() {
      const columns = Math.max(this.libraryVirtualColumnCount, 1);
      const rows = [];
      for (let index = 0; index < this.filteredItems.length; index += columns) {
        const items = this.filteredItems.slice(index, index + columns);
        rows.push({
          key: `${this.viewMode}-${index}-${items[0] ? items[0].key : 'empty'}`,
          items,
        });
      }
      return rows;
    },
    libraryVirtualRowSize() {
      return this.viewMode === 'grid' ? 244 : 82;
    },
    libraryVirtualKeeps() {
      return this.viewMode === 'grid' ? 18 : 48;
    },
    libraryVirtualHeight() {
      return this.viewMode === 'grid'
        ? 'calc(100vh - var(--navbar-top-offset) - 306px)'
        : 'calc(100vh - var(--navbar-top-offset) - 286px)';
    },
    libraryGridStyle() {
      if (this.viewMode !== 'grid') return {};
      return {
        '--library-grid-columns': this.libraryGridColumnCount,
      };
    },
    currentVirtualOffset() {
      const saved =
        this.libraryPositionMemory[
          this.libraryPositionKey(this.flowType, this.libraryMode, this.viewMode)
        ];
      return saved ? Number(saved.virtualScrollTop) || 0 : 0;
    },
    filteredItems() {
      if (this.sortMode === 'name') {
        return this.activeItems
          .filter(item => {
            const keyword = this.searchKeyword.toLowerCase();
            if (!keyword) return true;
            return `${item.title} ${item.meta}`.toLowerCase().includes(keyword);
          })
          .slice()
          .sort((a, b) => a.title.localeCompare(b.title));
      }
      if (this.sortMode === 'artist') {
        return this.activeItems
          .filter(item => {
            const keyword = this.searchKeyword.toLowerCase();
            if (!keyword) return true;
            return `${item.title} ${item.meta}`.toLowerCase().includes(keyword);
          })
          .slice()
          .sort((a, b) => (a.artist || '').localeCompare(b.artist || ''));
      }
      return filterRecentItems(
        this.activeItems,
        this.searchKeyword,
        this.flowType === 'likedTracks' || this.flowType === 'likedPlaylists'
      );
    },
    currentCoverFlowItem() {
      return this.filteredItems[this.coverFlowIndex] || null;
    },
    visibleCoverFlowItems() {
      const entries = [];
      const total = this.filteredItems.length;
      if (total === 0) return entries;
      const position = clamp(this.coverFlowPosition, 0, total - 1);
      const center = Math.round(position);
      for (let slot = -5; slot <= 5; slot += 1) {
        const index = center + slot;
        if (index < 0 || index >= total) continue;
        entries.push({
          item: this.filteredItems[index],
          index,
          offset: index - position,
        });
      }
      return entries;
    },
  },
  watch: {
    'data.loginMode'(newMode, oldMode) {
      // 登录态变化（如扫码登录成功或启动后登录恢复完成）后，
      // 若音乐库尚未成功加载则自动重试，避免停留在空白状态。
      if (newMode && !this.libraryDataLoaded && !this.libraryDataPromise) {
        this.loadData();
      }
    },
    'data.user.userId'(newId, oldId) {
      if (newId && !this.libraryDataLoaded && !this.libraryDataPromise) {
        this.loadData();
      }
    },
    flowType(newType, oldType) {
      this.saveLibraryPosition(oldType, this.libraryMode, this.viewMode);
      this.searchKeyword = '';
      this.restoreLibraryPosition(newType, this.libraryMode, this.viewMode);
    },
    libraryMode(newMode, oldMode) {
      this.saveLibraryPosition(this.flowType, oldMode, this.viewMode);
      this.restoreLibraryPosition(this.flowType, newMode, this.viewMode);
    },
    viewMode(newMode, oldMode) {
      this.saveLibraryPosition(this.flowType, this.libraryMode, oldMode);
      this.restoreLibraryPosition(this.flowType, this.libraryMode, newMode);
    },
    filteredItems(newItems) {
      this.coverFlowIndex = clamp(
        this.coverFlowIndex,
        0,
        Math.max(newItems.length - 1, 0)
      );
      this.coverFlowPosition = clamp(
        this.coverFlowPosition,
        0,
        Math.max(newItems.length - 1, 0)
      );
      this.coverFlowTargetIndex =
        this.coverFlowTargetIndex === null
          ? null
          : clamp(this.coverFlowTargetIndex, 0, Math.max(newItems.length - 1, 0));
      this.$nextTick(() => {
        this.updateVirtualGridMetrics();
        this.ensureLikedCardsCanScroll();
      });
    },
  },
  created() {
    this._libraryProgressTimer = window.setTimeout(() => {
      if (!this.show) NProgress.start();
    }, 1000);
    this.loadData();
  },
  mounted() {
    this.$nextTick(() => {
      this.updateVirtualGridMetrics();
    });
    window.addEventListener('resize', this.scheduleVirtualGridMetricsUpdate, {
      passive: true,
    });
  },
  activated() {
    this.updateVirtualGridMetrics();
    if (!this.libraryDataLoaded) this.loadData();
    dailyTask();
    this.$nextTick(this.restoreLibraryPosition);
  },
  deactivated() {
    this.saveLibraryPosition();
  },
    beforeDestroy() {
      this.saveLibraryPosition();
      if (this.scrollFrame) window.cancelAnimationFrame(this.scrollFrame);
      if (this.coverFlowFrame) window.cancelAnimationFrame(this.coverFlowFrame);
      if (this.virtualScrollFrame) {
      window.cancelAnimationFrame(this.virtualScrollFrame);
    }
    if (this.restorePositionFrame) {
      window.cancelAnimationFrame(this.restorePositionFrame);
    }
    if (this.libraryGridResizeFrame) {
      window.cancelAnimationFrame(this.libraryGridResizeFrame);
    }
    this.cancelLibraryCardAnimations();
    window.removeEventListener('resize', this.scheduleVirtualGridMetricsUpdate);
    window.clearTimeout(this._libraryProgressTimer);
    window.clearTimeout(this._likedSongLoadTimer);
  },
  methods: {
    ...mapActions(['showToast', 'likeATrack']),
    ...mapMutations(['updateData', 'updateModal']),
    scheduleVirtualGridMetricsUpdate() {
      if (this.libraryGridResizeFrame) return;
      this.libraryGridResizeFrame = window.requestAnimationFrame(() => {
        this.libraryGridResizeFrame = null;
        this.updateVirtualGridMetrics();
      });
    },
    updateVirtualGridMetrics() {
      const el = this.$refs.libraryContent;
      const measuredWidth = el ? el.clientWidth : 0;
      const width =
        measuredWidth > 0
          ? measuredWidth
          : Math.max(320, window.innerWidth - 720);
      const minCardWidth = window.innerWidth <= 700 ? 150 : 164;
      const gap = window.innerWidth <= 700 ? 14 : 18;
      const columns = Math.max(1, Math.floor((width + gap) / (minCardWidth + gap)));
      if (columns !== this.libraryGridColumnCount) {
        const previousRects = this.captureLibraryCardRects();
        this.cancelLibraryCardAnimations();
        this.libraryGridColumnCount = columns;
        this.$nextTick(() => {
          this.animateLibraryCardLayout(previousRects);
          this.restoreActiveVirtualOffset(this.currentVirtualOffset);
        });
      }
    },
    captureLibraryCardRects() {
      if (this.viewMode !== 'grid') return {};
      const cards = this.$el
        ? this.$el.querySelectorAll('.library-card[data-library-key]')
        : [];
      const maxCapturedCards = 72;
      const rects = {};
      let capturedCount = 0;
      for (const card of Array.from(cards)) {
        if (capturedCount >= maxCapturedCards) break;
        const rect = card.getBoundingClientRect();
        if (!this.isRectNearViewport(rect)) continue;
        rects[card.dataset.libraryKey] = {
          left: rect.left,
          top: rect.top,
          width: rect.width,
          height: rect.height,
        };
        capturedCount += 1;
      }
      return rects;
    },
    isRectNearViewport(rect) {
      const margin = window.innerHeight || 720;
      return rect.bottom >= -margin && rect.top <= margin * 2;
    },
    cancelLibraryCardAnimations() {
      this.libraryCardAnimations.forEach(({ animation, card }) => {
        animation.cancel();
        if (card) card.style.willChange = '';
      });
      this.libraryCardAnimations = [];
    },
    animateLibraryCardLayout(previousRects = {}) {
      if (this.viewMode !== 'grid') return;
      const cards = this.$el
        ? this.$el.querySelectorAll('.library-card[data-library-key]')
        : [];
      Array.from(cards).forEach(card => {
        const previous = previousRects[card.dataset.libraryKey];
        if (!previous) return;
        const current = card.getBoundingClientRect();
        const deltaX = previous.left - current.left;
        const deltaY = previous.top - current.top;
        const rawScale = current.width > 0 ? previous.width / current.width : 1;
        const scale = clamp(rawScale, 0.72, 1.38);
        const moved = Math.abs(deltaX) >= 0.5 || Math.abs(deltaY) >= 0.5;
        const resized = Math.abs(scale - 1) >= 0.025;
        if (!moved && !resized) return;
        if (card.animate) {
          const distance = Math.hypot(deltaX, deltaY);
          card.style.willChange = 'transform';
          const animation = card.animate(
            [
              {
                transform: `translate3d(${deltaX}px, ${deltaY}px, 0) scale(${scale})`,
                transformOrigin: 'top left',
              },
              {
                transform: 'translate3d(0, 0, 0)',
                transformOrigin: 'top left',
              },
            ],
            {
              duration: clamp(180 + distance * 0.08, 200, 320),
              easing: 'cubic-bezier(0.22, 0.9, 0.25, 1)',
            }
          );
          const animationRecord = { animation, card };
          const cleanup = () => {
            card.style.willChange = '';
            this.libraryCardAnimations = this.libraryCardAnimations.filter(
              record => record !== animationRecord
            );
          };
          animation.addEventListener('finish', cleanup, { once: true });
          animation.addEventListener('cancel', cleanup, { once: true });
          this.libraryCardAnimations.push(animationRecord);
        }
      });
    },
    getActiveVirtualOffset() {
      if (this.showTrackListView && this.$refs.trackList?.getVirtualOffset) {
        return this.$refs.trackList.getVirtualOffset();
      }
      if (this.$refs.libraryItemsVirtual?.getScrollOffset) {
        return this.$refs.libraryItemsVirtual.getScrollOffset();
      }
      return 0;
    },
    restoreActiveVirtualOffset(offset = 0) {
      if (this.showTrackListView && this.$refs.trackList?.scrollToVirtualOffset) {
        this.$refs.trackList.scrollToVirtualOffset(offset);
        return;
      }
      if (this.$refs.libraryItemsVirtual?.scrollToOffset) {
        this.$refs.libraryItemsVirtual.scrollToOffset(offset);
      }
    },
    loadData() {
      if (this.libraryDataPromise) return this.libraryDataPromise;
      if (this.libraryDataLoaded) {
        this.finishInitialLibraryLoad();
        return Promise.resolve();
      }

      const ensureUserProfile =
        this.data.user && this.data.user.userId
          ? Promise.resolve()
          : this.restoreNeteaseUrlProfile().then(() =>
              this.$store.dispatch('fetchUserProfile')
            );
      this.libraryDataPromise = ensureUserProfile
        .then(() => {
          this.finishInitialLibraryLoad();
          if (!(this.data.user && this.data.user.userId)) {
            // 登录态尚未恢复完成，保持未加载状态以便登录完成后重试
            this.libraryDataLoaded = false;
            return Promise.resolve();
          }
          return this.$store
            .dispatch('fetchLikedPlaylist')
            .then(() => this.loadLibraryBackgroundData())
            .then(() => {
              this.libraryDataLoaded = true;
            });
        })
        .catch(error => {
          // 加载失败时不要标记为已加载，允许后续重试
          this.libraryDataLoaded = false;
          this.showToast(`音乐库加载失败：${error && error.message ? error.message : error}`);
        })
        .finally(() => {
          this.finishInitialLibraryLoad();
          this.libraryDataPromise = null;
        });
      return this.libraryDataPromise;
    },
    finishInitialLibraryLoad() {
      window.clearTimeout(this._libraryProgressTimer);
      NProgress.done();
      this.show = true;
      this.$nextTick(() => {
        this.updateVirtualGridMetrics();
        this.restoreLibraryPosition();
      });
    },
    loadLibraryBackgroundData() {
      if (this.libraryBackgroundDataLoaded || this.libraryBackgroundLoadPromise) {
        return this.libraryBackgroundLoadPromise || Promise.resolve();
      }

      this.libraryBackgroundLoadPromise = Promise.all([
        this.$store.dispatch('fetchLikedSongsWithDetails'),
        this.$store.dispatch('fetchLikedSongs'),
        this.$store.dispatch('fetchLikedAlbums'),
        this.$store.dispatch('fetchLikedArtists'),
        this.$store.dispatch('fetchLikedMVs'),
        this.$store.dispatch('fetchCloudDisk'),
        this.$store.dispatch('fetchPlayHistory'),
      ])
        .then(() => {
          this.libraryBackgroundDataLoaded = true;
        })
        .finally(() => {
          this.libraryBackgroundLoadPromise = null;
        });
      return this.libraryBackgroundLoadPromise;
    },
    normalizeNeteaseUrlProfile(result = {}) {
      return (
        result.profile ||
        result.account ||
        (result.member &&
          result.member.account_probe &&
          result.member.account_probe.profile) ||
        (result.account_probe && result.account_probe.profile) ||
        (result.data && result.data.profile) ||
        (result.data && result.data.account) ||
        {}
      );
    },
    restoreNeteaseUrlProfile() {
      return getNeteaseUrlLoginStatus({ probeAccount: true })
        .then(result => {
          const profile = this.normalizeNeteaseUrlProfile(result);
          setNeteaseUrlLoginState(profile);
          if (profile.userId) {
            this.updateData({ key: 'user', value: profile });
            this.updateData({ key: 'loginMode', value: 'account' });
          }
        })
        .catch(() => Promise.resolve());
    },
    selectFlowType(type) {
      if (!FLOW_FILTER_TYPES[type] || type === this.flowType) return;
      this.flowType = type;
    },
    toggleLibraryMode(isCoverFlow) {
      if (isCoverFlow) {
        this.openCoverFlowMode();
      } else if (this.libraryMode !== 'grid') {
        this.libraryMode = 'grid';
      }
    },
    openCoverFlowMode() {
      this.libraryMode = 'coverflow';
      this.coverFlowIndex = clamp(
        this.coverFlowIndex,
        0,
        Math.max(this.filteredItems.length - 1, 0)
      );
      this.coverFlowPosition = this.coverFlowIndex;
      this.coverFlowVelocity = 0;
      this.coverFlowTargetIndex = this.coverFlowIndex;
    },
    selectCoverFlowIndex(index) {
      const nextIndex = clamp(index, 0, Math.max(this.filteredItems.length - 1, 0));
      this.coverFlowIndex = nextIndex;
      this.coverFlowTargetIndex = nextIndex;
      this.coverFlowVelocity += (nextIndex - this.coverFlowPosition) * 0.28;
      this.startCoverFlowInertia();
      this.saveLibraryPosition();
      if (this.flowType === 'likedTracks') this.loadMoreLikedSongDetailsNearTail();
    },
    stepCoverFlow(direction) {
      const baseIndex = Math.round(this.coverFlowPosition);
      this.selectCoverFlowIndex(baseIndex + direction);
    },
    onCoverFlowWheel(event) {
      const rawDelta =
        Math.abs(event.deltaY) >= Math.abs(event.deltaX)
          ? event.deltaY
          : event.deltaX;
      if (rawDelta === 0) return;
      const force = clamp(rawDelta / 420, -2.4, 2.4);
      this.coverFlowTargetIndex = null;
      this.coverFlowVelocity = clamp(
        this.coverFlowVelocity + force,
        -3.2,
        3.2
      );
      this.startCoverFlowInertia();
    },
    startCoverFlowInertia() {
      if (this.coverFlowFrame) return;
      this.coverFlowAnimating = true;
      this.coverFlowLastFrameTime = performance.now();
      this.coverFlowFrame = window.requestAnimationFrame(this.tickCoverFlowInertia);
    },
    tickCoverFlowInertia(now) {
      this.coverFlowFrame = null;
      const total = this.filteredItems.length;
      if (total <= 0) {
        this.coverFlowAnimating = false;
        return;
      }
      const maxIndex = total - 1;
      const elapsed = Math.min(Math.max(now - this.coverFlowLastFrameTime, 8), 32);
      const frameScale = elapsed / 16.67;
      this.coverFlowLastFrameTime = now;

      const snapIndex =
        this.coverFlowTargetIndex === null
          ? Math.round(this.coverFlowPosition)
          : this.coverFlowTargetIndex;
      const spring = (snapIndex - this.coverFlowPosition) * 0.085;
      const friction = this.coverFlowTargetIndex === null ? 0.86 : 0.74;
      this.coverFlowVelocity =
        (this.coverFlowVelocity + spring * frameScale) *
        Math.pow(friction, frameScale);
      this.coverFlowPosition = clamp(
        this.coverFlowPosition + this.coverFlowVelocity * frameScale,
        0,
        maxIndex
      );

      if (
        (this.coverFlowPosition <= 0 && this.coverFlowVelocity < 0) ||
        (this.coverFlowPosition >= maxIndex && this.coverFlowVelocity > 0)
      ) {
        this.coverFlowVelocity *= -0.22;
      }

      const roundedIndex = clamp(Math.round(this.coverFlowPosition), 0, maxIndex);
      if (roundedIndex !== this.coverFlowIndex) {
        this.coverFlowIndex = roundedIndex;
        if (this.flowType === 'likedTracks') this.loadMoreLikedSongDetailsNearTail();
      }

      const settled =
        Math.abs(this.coverFlowVelocity) < 0.004 &&
        Math.abs(this.coverFlowPosition - roundedIndex) < 0.004;
      if (settled) {
        this.coverFlowPosition = roundedIndex;
        this.coverFlowVelocity = 0;
        this.coverFlowTargetIndex = null;
        this.coverFlowAnimating = false;
        this.saveLibraryPosition();
        return;
      }

      this.coverFlowFrame = window.requestAnimationFrame(this.tickCoverFlowInertia);
    },
    coverFlowCardStyle(offset) {
      const direction = Math.sign(offset);
      const amount = Math.abs(offset);
      return {
        '--coverflow-x': `${direction * Math.min(520, 178 * amount)}px`,
        '--coverflow-z': `${-amount * 92}px`,
        '--coverflow-rotate': `${-direction * Math.min(67, 18 + amount * 12)}deg`,
        '--coverflow-scale': 1 - Math.min(amount * 0.085, 0.36),
        '--coverflow-opacity': amount > 4.8 ? 0 : 1,
        '--coverflow-z-index': Math.round(30 - amount * 2),
      };
    },
    sidebarSwitchIcon(type) {
      if (type === 'likedAlbums') return 'fm';
      if (type === 'likedPlaylists') return 'list';
      return 'heart-solid';
    },
    coverImageSrc(item, size = 640) {
      return item && item.cover ? resizeImageUrl(item.cover, size) : '';
    },
    formatArtists(artists = []) {
      if (!Array.isArray(artists)) return (artists && artists.name) || '';
      return artists
        .filter(Boolean)
        .map(artist => artist.name)
        .filter(Boolean)
        .join(' / ');
    },
    formatYear(timestamp) {
      if (!timestamp) return '';
      const year = new Date(timestamp).getFullYear();
      return Number.isFinite(year) ? String(year) : '';
    },
    formatDuration(milliseconds) {
      const totalSeconds = Math.floor(Number(milliseconds || 0) / 1000);
      return `${Math.floor(totalSeconds / 60)}:${String(totalSeconds % 60).padStart(2, '0')}`;
    },
    isLikedTrack(track) {
      const id = track && (track.id || track.songId);
      return Boolean(id && (this.liked.songs || []).includes(id));
    },
    activateItem(item) {
      if (item.type === 'track') {
        this.playItem(item);
        return;
      }
      this.openItem(item);
    },
    openItem(item) {
      if (!item) return;
      if (item.type === 'album') {
        this.$router.push({ path: `/album/${item.id}` });
      } else if (item.type === 'playlist') {
        this.$router.push({ path: `/playlist/${item.id}` });
      } else if (item.track && item.track.al && item.track.al.id) {
        this.$router.push({ path: `/album/${item.track.al.id}` });
      }
    },
    loadItemTracks(item) {
      if (!item) return Promise.resolve([]);
      if (item.type === 'track') return Promise.resolve([item.track]);
      if (item._tracks) return Promise.resolve(item._tracks);

      const request =
        item.type === 'album'
          ? getAlbum(item.id).then(data => data.songs || [])
          : getPlaylistDetail(item.id, true).then(data => {
              const playlist = data.playlist || {};
              const tracks = playlist.tracks || [];
              const ids = (playlist.trackIds || []).slice(0, 80);
              if (tracks.length >= ids.length || ids.length === 0) {
                return tracks.slice(0, 80);
              }
              return getTrackDetail(ids.map(track => track.id).join(',')).then(
                result => result.songs || tracks
              );
            });

      return request
        .then(tracks => {
          this.$set(item, '_tracks', tracks.filter(Boolean));
          return item._tracks;
        })
        .catch(error => {
          this.showToast(`曲目加载失败：${error && error.message ? error.message : error}`);
          return [];
        });
    },
    playItem(item) {
      this.loadItemTracks(item).then(tracks => {
        const ids = tracks.map(track => track && (track.id || track.songId)).filter(Boolean);
        if (ids.length === 0) return;
        if (item.type === 'album' || item.type === 'playlist') {
          this.player.replacePlaylist(ids, item.id, item.type, ids[0]);
        } else {
          this.player.addTrackToPlayNext(ids[0], true);
        }
      });
    },
    queueItem(item) {
      this.loadItemTracks(item).then(tracks => {
        const ids = tracks.map(track => track && (track.id || track.songId)).filter(Boolean);
        ids.forEach(id => this.player.addTrackToPlayNext(id));
        if (ids.length > 0) this.showToast(`已加入播放队列：${ids.length} 首`);
      });
    },
    playAll() {
      const items = this.filteredItems;
      if (items.length === 0) return;
      if (this.flowType === 'likedTracks') {
        const ids = items.map(item => item.id).filter(Boolean);
        this.player.replacePlaylist(ids, 0, 'artist', ids[0]);
        return;
      }
      this.playItem(items[0]);
    },
    toggleLike(track) {
      const id = track && (track.id || track.songId);
      if (id) this.likeATrack(id);
    },
    addTrackToPlaylist(track) {
      const id = track && (track.id || track.songId);
      if (!id) return;
      if (!isAccountLoggedIn()) {
        this.showToast('需要登录后添加到歌单');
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
        value: id,
      });
    },
    openItemMenu(event, item) {
      this.selectedItem = item;
      this.$refs.itemMenu.openMenu(event);
    },
    closeMenu() {
      this.selectedItem = null;
    },
    playSelectedItem() {
      const item = this.selectedItem;
      this.playItem(item);
    },
    queueSelectedItem() {
      const item = this.selectedItem;
      this.queueItem(item);
    },
    toggleSelectedLike() {
      if (this.selectedItem) this.toggleLike(this.selectedItem.track);
    },
    openSelectedItem() {
      if (this.selectedItem) this.openItem(this.selectedItem);
    },
    handleLibraryScroll() {
      if (this.scrollFrame) return;
      this.scrollFrame = window.requestAnimationFrame(() => {
        this.scrollFrame = null;
        const el = this.$refs.libraryContent;
        this.saveLibraryPosition();
        if (!el || this.flowType !== 'likedTracks') return;
        if (el.scrollTop + el.clientHeight >= el.scrollHeight - 560) {
          this.loadMoreLikedSongDetails();
        }
      });
    },
    ensureLikedCardsCanScroll() {
      if (
        this.flowType !== 'likedTracks' ||
        this.libraryMode !== 'grid' ||
        this.viewMode !== 'grid'
      ) {
        return;
      }
      const el = this.$refs.libraryContent;
      if (!el || this.liked.songsWithDetailsFinished) return;
      if (el.scrollHeight <= el.clientHeight + 360) {
        this.loadMoreLikedSongDetails();
      }
    },
    handleVirtualListScroll(payload = {}) {
      if (this.virtualScrollFrame) return;
      this.virtualScrollFrame = window.requestAnimationFrame(() => {
        this.virtualScrollFrame = null;
        this.saveLibraryPosition();
        if (this.flowType !== 'likedTracks') return;
        const { scrollTop = 0, clientHeight = 0, scrollHeight = 0 } = payload;
        if (scrollTop + clientHeight >= scrollHeight - 560) {
          this.loadMoreLikedSongDetails();
        }
      });
    },
    loadMoreLikedSongDetails() {
      if (
        this.likedSongLoadPromise ||
        this.liked.songsWithDetailsLoading ||
        this.liked.songsWithDetailsFinished
      ) {
        return;
      }
      this.likedSongLoadPromise = this.$store
        .dispatch('fetchMoreLikedSongsWithDetails')
        .finally(() => {
          this.likedSongLoadPromise = null;
        });
    },
    loadMoreLikedSongDetailsNearTail() {
      if (this.flowType !== 'likedTracks') return;
      if (this.coverFlowIndex >= this.filteredItems.length - 12) {
        this.loadMoreLikedSongDetails();
      }
    },
    libraryPositionKey(
      type = this.flowType,
      mode = this.libraryMode,
      view = this.viewMode
    ) {
      return `${type}:${mode}:${mode === 'coverflow' ? 'flow' : view}`;
    },
    saveLibraryPosition(
      type = this.flowType,
      mode = this.libraryMode,
      view = this.viewMode
    ) {
      if (!type || !mode) return;
      const el = this.$refs.libraryContent;
      this.$set(
        this.libraryPositionMemory,
        this.libraryPositionKey(type, mode, view),
        {
          scrollTop: el ? el.scrollTop : 0,
          virtualScrollTop: this.getActiveVirtualOffset(),
          coverFlowIndex: this.coverFlowIndex,
        }
      );
    },
    restoreLibraryPosition(
      type = this.flowType,
      mode = this.libraryMode,
      view = this.viewMode
    ) {
      if (this.restorePositionFrame) {
        window.cancelAnimationFrame(this.restorePositionFrame);
      }
      this.$nextTick(() => {
        this.restorePositionFrame = window.requestAnimationFrame(() => {
          this.restorePositionFrame = null;
          const saved =
            this.libraryPositionMemory[this.libraryPositionKey(type, mode, view)];
          const maxIndex = Math.max(this.filteredItems.length - 1, 0);
          this.coverFlowIndex = clamp(
            saved ? Number(saved.coverFlowIndex) || 0 : 0,
            0,
            maxIndex
          );
          this.coverFlowPosition = this.coverFlowIndex;
          this.coverFlowVelocity = 0;
          this.coverFlowTargetIndex = null;
          const el = this.$refs.libraryContent;
          if (el) el.scrollTop = saved ? Number(saved.scrollTop) || 0 : 0;
          this.$nextTick(() =>
            this.restoreActiveVirtualOffset(
              saved ? Number(saved.virtualScrollTop) || 0 : 0
            )
          );
          this.loadMoreLikedSongDetailsNearTail();
        });
      });
    },
  },
};
</script>

<style lang="scss" scoped>
.library-page {
  height: calc(100vh - var(--navbar-top-offset) - 112px);
  min-height: 520px;
  color: var(--color-text);
  -webkit-app-region: no-drag;
}

.library-content.is-list-layout {
  width: 100%;
  margin-right: 0;
  overflow-x: hidden;
}

.library-unavailable {
  max-width: 640px;
  margin: 18vh auto 0;
  padding: 36px;
  border-radius: 20px;
  background: var(--color-secondary-bg);
  text-align: left;

  h1 {
    margin: 0 0 14px;
    font-size: 34px;
  }

  p {
    margin: 0;
    line-height: 1.75;
    opacity: 0.72;
  }

  .actions {
    display: flex;
    gap: 12px;
    margin-top: 28px;
  }

  button {
    padding: 10px 18px;
    border-radius: 8px;
    background: var(--color-primary-bg);
    color: var(--color-primary);
    font-weight: 700;
    transition: transform 160ms ease, background 160ms ease;

    &:hover {
      background: var(--color-primary-bg-for-transparent);
      transform: translateY(-1px);
    }

    &:active {
      transform: scale(0.96);
    }
  }
}

.library-workspace {
  display: grid;
  grid-template-columns: 224px minmax(0, 1fr);
  gap: 28px;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.library-rail {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 8px 16px 12px 0;
  border-right: 1px solid rgba(255, 255, 255, 0.08);
}

.rail-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 24px;
  font-size: 20px;
  font-weight: 800;

  .svg-icon {
    width: 22px;
    height: 22px;
    color: var(--color-primary);
  }
}

.rail-group {
  display: grid;
  gap: 5px;
}

.rail-label {
  margin: 0 10px 8px;
  color: var(--color-text);
  font-size: 12px;
  font-weight: 600;
  opacity: 0.42;
}

.rail-item {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  min-height: 46px;
  padding: 0 10px;
  border-radius: 9px;
  color: var(--color-text);
  opacity: 0.6;
  text-align: left;
  transition: color 160ms ease, background-color 160ms ease, opacity 160ms ease;
  -webkit-app-region: no-drag;

  .svg-icon {
    width: 22px;
    height: 22px;
  }

  strong {
    overflow: hidden;
    font-size: 14px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &:hover,
  &:focus-visible,
  &.active {
    color: var(--color-text);
    opacity: 1;
    background: var(--color-secondary-bg-for-transparent);
    outline: none;
  }

  &.active {
    box-shadow: inset 3px 0 0 var(--color-primary);
  }
}

.rail-count {
  padding-left: 6px;
  color: var(--color-text);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  opacity: 0.48;
}

.rail-status {
  display: grid;
  gap: 8px;
  margin-top: auto;
  padding-top: 24px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.rail-mode-switch {
  display: grid;
  place-items: center;
  margin-bottom: 12px;
  min-height: 39px;
  padding: 0 2px;

  .switch {
    position: relative;
    isolation: isolate;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    flex: 0 0 auto;
    width: 178px;
    min-height: 38px;
    border-radius: 9999px;
    color: #fff;
    cursor: pointer;
    user-select: none;
    --_switch-bg-clr: var(--color-secondary-bg);
    --_switch-padding: 4px;
    --_slider-bg-clr: rgba(12, 74, 110, 0.65);
    --_slider-bg-clr-on: rgba(12, 74, 110, 1);
    --_switch-easing: cubic-bezier(0.47, 1.64, 0.41, 0.8);
  }

  .switch input[type='checkbox'] {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
  }

  .switch > span {
    position: relative;
    z-index: 1;
    display: grid;
    place-items: center;
    min-width: 0;
    padding: 0 10px;
    font-size: 11px;
    font-weight: 700;
    line-height: 1;
    white-space: nowrap;
    opacity: 0.58;
    transition: opacity 220ms ease-in-out 90ms;
  }

  .switch::before,
  .switch::after {
    content: '';
    position: absolute;
    border-radius: inherit;
    pointer-events: none;
  }

  .switch::before {
    z-index: -1;
    inset: var(--_switch-padding) 50% var(--_switch-padding)
      var(--_switch-padding);
    background: var(--_slider-bg-clr);
    box-shadow: inset 0 1px 1px rgba(0, 0, 0, 0.3),
      0 1px rgba(255, 255, 255, 0.3);
    transition: inset 420ms var(--_switch-easing),
      background-color 260ms ease-in-out;
  }

  .switch::after {
    z-index: -2;
    inset: 0;
    background: var(--_switch-bg-clr);
  }

  .switch:focus-within::after {
    inset: -3px;
  }

  .switch.is-coverflow::before {
    inset: var(--_switch-padding) var(--_switch-padding) var(--_switch-padding)
      50%;
    background: var(--_slider-bg-clr-on);
  }

  .switch:not(.is-coverflow) > span:first-of-type,
  .switch.is-coverflow > span:last-of-type {
    opacity: 1;
  }
}

.rail-status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 26px;
  padding: 0 10px;
  color: var(--color-text);
  font-size: 12px;

  span {
    opacity: 0.5;
  }

  strong {
    font-variant-numeric: tabular-nums;
  }
}

.library-content {
  position: relative;
  min-width: 0;
  min-height: 0;
  padding: 8px 0 28px;
  overflow: auto;
  scrollbar-width: none;
  -webkit-app-region: no-drag;
}

.library-mode-stack {
  position: relative;
  min-width: 0;
}

.library-mode-panel {
  width: 100%;
  min-width: 0;
}

.library-mode-enter-active,
.library-mode-leave-active {
  transition: opacity 220ms ease,
    transform 280ms cubic-bezier(0.22, 0.9, 0.25, 1);
  will-change: opacity, transform;
}

.library-mode-enter {
  opacity: 0;
  transform: translate3d(0, 18px, 0) scale(0.985);
}

.library-mode-leave-to {
  opacity: 0;
  transform: translate3d(0, -14px, 0) scale(0.985);
}

.library-mode-stack > .library-mode-leave-active {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.library-content::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.library-content::-webkit-scrollbar-track {
  background: transparent;
}

.library-content::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
}

.content-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;

  h2 {
    margin: 0;
    font-size: clamp(28px, 3vw, 42px);
    line-height: 1.05;
  }

  p {
    margin: 10px 0 0;
    color: var(--color-text);
    font-size: 14px;
    opacity: 0.52;
  }
}

.content-tools {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
  -webkit-app-region: no-drag;
}

.library-search {
  display: flex;
  align-items: center;
  width: min(240px, 28vw);
  min-width: 160px;
  height: 40px;
  padding: 0 12px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  background: var(--color-secondary-bg-for-transparent);
  color: var(--color-text);

  .svg-icon {
    flex: 0 0 16px;
    width: 16px;
    height: 16px;
    margin-right: 8px;
    opacity: 0.5;
  }

  &:focus-within {
    border-color: var(--color-primary);
  }

  input {
    width: 100%;
    min-width: 0;
    border: 0;
    outline: 0;
    background: transparent;
    color: inherit;
    font-size: 13px;
  }
}

.sort-select {
  width: 128px;
  :deep(.el-select__wrapper) {
    min-height: 40px;
    padding: 0 12px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    background: var(--color-secondary-bg-for-transparent);
    box-shadow: none;
  }
  :deep(.el-select__placeholder),
  :deep(.el-select__caret) {
    color: var(--color-text);
    font-size: 13px;
  }
}

:global(.library-sort-popper.el-popper) {
  --el-bg-color-overlay: var(--color-navbar-bg);
  --el-border-color-light: rgba(255, 255, 255, 0.08);
  --el-border-radius-base: 8px;
  --el-text-color-regular: var(--color-text);
  backdrop-filter: saturate(180%) blur(20px);
}

:global(.library-sort-popper .el-select-dropdown__item) {
  color: var(--color-text);
}

:global(.library-sort-popper .el-select-dropdown__item.is-hovering) {
  background: var(--color-secondary-bg-for-transparent);
}

:global(.library-sort-popper .el-select-dropdown__item.is-selected) {
  color: var(--color-primary);
  font-weight: 600;
}

.view-switch {
  display: flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  background: var(--color-secondary-bg-for-transparent);
}

.icon-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  color: var(--color-text);
  opacity: 0.52;
  transition: color 160ms ease, background 160ms ease, opacity 160ms ease,
    transform 160ms ease;
  -webkit-app-region: no-drag;

  .svg-icon {
    width: 19px;
    height: 19px;
  }

  &:hover,
  &:focus-visible,
  &.active {
    color: var(--color-text);
    opacity: 1;
    background: var(--color-secondary-bg);
    outline: none;
  }

  &:active {
    transform: scale(0.94);
  }
}

.summary-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 30px 0 28px;
  padding: 14px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.summary-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 14px;
  color: var(--color-text);
  font-size: 13px;

  & + & {
    border-left: 1px solid rgba(255, 255, 255, 0.08);
  }

  span {
    opacity: 0.52;
  }

  strong {
    font-size: 18px;
    font-variant-numeric: tabular-nums;
  }
}

.section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;

  h3 {
    margin: 0;
    font-size: 18px;
  }
}

.play-all-button {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 36px;
  padding: 0 12px;
  border-radius: 9px;
  background: var(--color-primary);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  transition: transform 160ms ease, filter 160ms ease;
  -webkit-app-region: no-drag;

  .svg-icon {
    width: 15px;
    height: 15px;
  }

  &:hover:not(:disabled) {
    filter: brightness(1.08);
    transform: translateY(-1px);
  }

  &:active:not(:disabled) {
    transform: scale(0.96);
  }

  &:disabled {
    cursor: default;
    opacity: 0.35;
  }
}

.library-items {
  display: grid;
  gap: 18px;
  width: 100%;

  &.is-grid {
    grid-template-columns: repeat(
      var(--library-grid-columns, 4),
      minmax(0, 1fr)
    );
  }

  &.is-list {
    grid-template-columns: 1fr;
    gap: 6px;
  }
}

.library-items.is-virtualized {
  display: block;
  gap: 0;
  max-height: max(320px, calc(100vh - var(--navbar-top-offset) - 260px));
  overflow: hidden;
  scrollbar-width: none;
}

.library-items.is-virtualized::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.library-virtual-row {
  min-width: 0;

  &.is-grid {
    display: grid;
    grid-template-columns: repeat(
      var(--library-grid-columns, 4),
      minmax(0, 1fr)
    );
    gap: 18px;
    padding-bottom: 18px;
  }

  &.is-list {
    display: grid;
    gap: 6px;
    padding-bottom: 6px;
  }
}

.library-track-list {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  overflow: hidden;
}

.library-track-list::v-deep .track {
  width: 100%;
  min-width: 0;
  box-sizing: border-box;
  border-radius: 8px;
}

.library-track-list::v-deep .track-cover {
  flex: 0 0 auto;
}

.library-track-list::v-deep .title-and-artist,
.library-track-list::v-deep .title-and-artist .container,
.library-track-list::v-deep .album {
  min-width: 0;
}

.library-track-list::v-deep .title,
.library-track-list::v-deep .artist,
.library-track-list::v-deep .album,
.library-track-list::v-deep .album a {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.library-track-list::v-deep .album {
  flex: 0 1 28%;
  -webkit-line-clamp: 1;
}

.library-track-list::v-deep .actions {
  flex: 0 0 52px;
  width: 52px;
}

.library-track-list::v-deep .time {
  flex: 0 0 46px;
  width: 46px;
  margin-right: 0;
}

.library-card {
  min-width: 0;
  border-radius: 10px;
  color: var(--color-text);
  content-visibility: auto;
  contain-intrinsic-size: 220px 260px;
  transition: background 160ms ease, transform 160ms ease;
  -webkit-app-region: no-drag;

  &:focus-visible {
    outline: 2px solid var(--color-primary);
    outline-offset: 4px;
  }

  .card-cover-wrap {
    position: relative;
    aspect-ratio: 1;
    overflow: hidden;
    border-radius: 9px;
    background: var(--color-secondary-bg);
    cursor: pointer;
  }

  .card-cover,
  .card-cover-image,
  .card-cover-missing {
    display: block;
    width: 100%;
    height: 100%;
  }

  .card-cover {
    position: absolute;
    inset: 0;
    overflow: hidden;
    border-radius: inherit;
  }

  .card-cover-image {
    object-fit: cover;
    user-select: none;
  }

  .card-cover-missing {
    display: grid;
    place-items: center;
    color: var(--color-text);
    opacity: 0.26;

    .svg-icon {
      width: 28px;
      height: 28px;
    }
  }

  .card-play {
    position: absolute;
    right: 10px;
    bottom: 10px;
    width: 40px;
    height: 40px;
    color: #fff;
    background: var(--color-primary);
    opacity: 0;
    transform: translateY(5px);
    transition: opacity 160ms ease, transform 160ms ease;
  }

  &:hover .card-play,
  &:focus-within .card-play {
    opacity: 1;
    transform: translateY(0);
  }

  &:hover .card-cover-wrap {
    box-shadow: 0 14px 28px rgba(0, 0, 0, 0.2);
  }
}

.card-meta {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 8px;
  padding: 10px 2px 0;
}

.card-title,
.card-subtitle {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-title {
  grid-column: 1;
  font-size: 14px;
  line-height: 1.25;
}

.card-subtitle {
  grid-column: 1;
  color: var(--color-text);
  font-size: 12px;
  line-height: 1.3;
  opacity: 0.5;
}

  .card-actions {
  grid-column: 2;
  grid-row: 1 / span 2;
  display: flex;
    align-items: flex-end;
  gap: 1px;

  .icon-button {
    width: 28px;
    height: 28px;
    border-radius: 7px;

    .svg-icon {
      width: 15px;
      height: 15px;
    }
  }
}

.library-items.is-list {
  width: 100%;

  .library-card {
    display: grid;
    grid-template-columns: 64px minmax(0, 1fr);
    gap: 14px;
    align-items: center;
    padding: 6px;
    border-radius: 9px;

    &:hover {
      background: var(--color-secondary-bg-for-transparent);
    }
  }

  .card-cover-wrap {
    width: 64px;
    height: 64px;
  }

  .card-play {
    right: 6px;
    bottom: 6px;
    width: 32px;
    height: 32px;
  }

  .card-meta {
    align-items: center;
    min-width: 0;
    padding: 0;
  }

  .card-actions {
    justify-content: flex-end;
  }
}

.empty-state {
  display: grid;
  place-items: center;
  gap: 8px;
  min-height: 220px;
  color: var(--color-text);
  text-align: center;
}

.empty-state strong {
  font-size: 22px;
}

.empty-state span,
.load-more-state {
  font-size: 13px;
  opacity: 0.52;
}

.load-more-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 42px;
  margin: 18px auto 4px;
  padding: 0 12px;
  color: var(--color-text);
  pointer-events: none;
  user-select: none;

  &::before,
  &::after {
    content: '';
    display: block;
    width: min(88px, 18vw);
    height: 1px;
    background: currentColor;
    opacity: 0.16;
  }
}

.load-more-state--loading {
  opacity: 0.64;
}

.load-more-state--hint {
  opacity: 0.42;
}

.load-more-state__pulse {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: var(--color-primary);
  box-shadow: 0 0 0 0 rgba(51, 94, 234, 0.26);
  animation: libraryLoadMorePulse 1.36s ease-out infinite;
}

.load-more-state__cue {
  width: 8px;
  height: 8px;
  border-right: 1.5px solid currentColor;
  border-bottom: 1.5px solid currentColor;
  transform: translateY(-2px) rotate(45deg);
  animation: libraryLoadMoreCue 1.5s ease-in-out infinite;
}

@keyframes libraryLoadMorePulse {
  0% {
    box-shadow: 0 0 0 0 rgba(51, 94, 234, 0.28);
    transform: scale(0.92);
  }
  70% {
    box-shadow: 0 0 0 8px rgba(51, 94, 234, 0);
    transform: scale(1);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(51, 94, 234, 0);
    transform: scale(0.92);
  }
}

@keyframes libraryLoadMoreCue {
  0%,
  100% {
    opacity: 0.28;
    transform: translateY(-3px) rotate(45deg);
  }
  50% {
    opacity: 0.72;
    transform: translateY(1px) rotate(45deg);
  }
}

.library-coverflow-mode {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-rows: minmax(360px, 1fr) auto;
  gap: 18px;
  min-height: min(680px, calc(100vh - 230px));
  overflow: hidden;
  border-radius: 14px;
  background: var(--color-body-bg);
  isolation: isolate;
}

.coverflow-stage {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 420px;
  overflow: hidden;
  perspective: 1400px;

  &::before {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 4;
    background: linear-gradient(
      90deg,
      var(--color-body-bg) 0%,
      rgba(0, 0, 0, 0) 13%,
      rgba(0, 0, 0, 0) 87%,
      var(--color-body-bg) 100%
    );
    pointer-events: none;
  }
}

.coverflow-strip {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
}

.coverflow-card {
  position: absolute;
  top: 50%;
  left: 50%;
  z-index: var(--coverflow-z-index);
  width: clamp(180px, 28vw, 420px);
  aspect-ratio: 1;
  opacity: var(--coverflow-opacity);
  outline: none;
  transform: translate3d(
      calc(-50% + var(--coverflow-x)),
      -50%,
      var(--coverflow-z)
    )
    rotateY(var(--coverflow-rotate)) scale(var(--coverflow-scale));
  transform-style: preserve-3d;
  transition: transform 260ms cubic-bezier(0.22, 0.9, 0.25, 1),
    opacity 180ms ease;
  will-change: transform, opacity;

  &:focus-visible .coverflow-cover {
    outline: 2px solid var(--color-primary);
    outline-offset: 6px;
  }
}

.library-coverflow-mode.is-coverflow-moving .coverflow-card {
  transition: transform 80ms linear, opacity 80ms linear;
}

.coverflow-cover {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: 8px;
  background: var(--color-secondary-bg);
  box-shadow: 0 20px 48px rgba(0, 0, 0, 0.22);
  cursor: pointer;
}

.coverflow-image,
.coverflow-image-tag,
.coverflow-missing {
  display: block;
  width: 100%;
  height: 100%;
}

.coverflow-image {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: inherit;
}

.coverflow-image-tag {
  object-fit: cover;
}

.coverflow-missing {
  display: grid;
  place-items: center;
  color: var(--color-text);
  opacity: 0.26;

  .svg-icon {
    width: 34px;
    height: 34px;
  }
}

.coverflow-play {
  position: absolute;
  right: 14px;
  bottom: 14px;
  width: 42px;
  height: 42px;
  color: #fff;
  background: var(--color-primary);
  opacity: 1;
}

.coverflow-step {
  position: absolute;
  top: 50%;
  z-index: 8;
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  color: var(--color-text);
  background: var(--color-secondary-bg-for-transparent);
  transform: translateY(-50%);
  transition: background 160ms ease, opacity 160ms ease, transform 160ms ease;

  .svg-icon {
    width: 22px;
    height: 22px;
  }

  &:hover:not(:disabled),
  &:focus-visible {
    background: var(--color-secondary-bg);
    outline: none;
  }

  &:active:not(:disabled) {
    transform: translateY(-50%) scale(0.94);
  }

  &:disabled {
    cursor: default;
    opacity: 0.24;
  }
}

.coverflow-step-prev {
  left: 18px;
}

.coverflow-step-next {
  right: 18px;
}

.coverflow-info {
  position: relative;
  z-index: 8;
  display: grid;
  justify-items: center;
  gap: 6px;
  padding: 0 20px 22px;
  text-align: center;

  strong,
  span {
    max-width: min(620px, 74vw);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  strong {
    font-size: 18px;
  }

  span {
    font-size: 13px;
    opacity: 0.56;
  }
}

.coverflow-actions {
  display: flex;
  gap: 6px;
  margin-top: 8px;

  button {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    border-radius: 9px;
    color: var(--color-text);
    background: var(--color-secondary-bg-for-transparent);
    transition: background 160ms ease, transform 160ms ease;

    &:hover,
    &:focus-visible {
      background: var(--color-secondary-bg);
      outline: none;
    }

    &:active {
      transform: scale(0.94);
    }
  }

  .svg-icon {
    width: 18px;
    height: 18px;
  }
}

@media (max-width: 920px) {
  .library-content.is-list-layout {
    width: 100%;
    margin-right: 0;
  }

  .library-workspace {
    grid-template-columns: 184px minmax(0, 1fr);
    gap: 20px;
  }

  .content-head {
    display: grid;
  }

  .content-tools {
    justify-content: flex-start;
  }

  .library-search {
    width: min(300px, 100%);
  }

  .library-track-list::v-deep .album {
    display: none;
  }
}

@media (max-width: 700px) {
  .library-page {
    min-height: 580px;
  }

  .library-content.is-list-layout {
    width: 100%;
    margin-right: 0;
  }

  .library-workspace {
    grid-template-columns: 1fr;
    overflow: auto;
  }

  .library-rail {
    display: block;
    min-height: auto;
    padding: 0 0 14px;
    border-right: 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  }

  .rail-title {
    margin-bottom: 14px;
  }

  .rail-group {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .rail-label,
  .rail-status {
    display: none;
  }

  .rail-item {
    grid-template-columns: 22px minmax(0, 1fr);
    min-height: 42px;
    padding: 0 8px;

    .rail-count {
      display: none;
    }
  }

  .library-content {
    overflow: visible;
  }

  .library-track-list::v-deep .track {
    padding: 7px 4px;
  }

  .library-track-list::v-deep .track-cover {
    width: 40px;
    height: 40px;
    margin-right: 10px;
  }

  .library-track-list::v-deep .actions {
    flex-basis: 40px;
    width: 40px;
  }

  .library-track-list::v-deep .time {
    display: none;
  }

  .summary-strip {
    margin-top: 20px;
  }

  .library-items.is-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }
}
</style>
