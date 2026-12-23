<template>
  <div
    v-show="show"
    class="playlist"
    :class="{
      'playlist--special-background': isCoverlessSpecialPlaylist,
      'playlist--custom-background': hasActivePlaylistBackground,
    }"
  >
    <RadarBackgroundEffect
      v-if="hasActivePlaylistBackground"
      class="radar-page-background"
      :variant="radarMaskVariant"
    />
    <div
      v-if="specialPlaylistInfo === undefined && !isLikeSongsPage"
      class="playlist-info"
    >
      <Cover
        :id="playlist.id"
        :image-url="playlist.coverImgUrl | resizeImage(1024)"
        :show-play-button="true"
        :always-show-shadow="true"
        :click-cover-to-play="true"
        :fixed-size="288"
        type="playlist"
        :cover-hover="false"
        :play-button-size="18"
        @click.right.native="openMenu"
      />
      <div class="info">
        <div class="title" @click.right="openMenu"
          ><span v-if="playlist.privacy === 10" class="lock-icon">
            <svg-icon icon-class="lock" /></span
          >{{ playlist.name }}</div
        >
        <div class="artist">
          Playlist by
          <span
            v-if="
              [
                5277771961, 5277965913, 5277969451, 5277778542, 5278068783,
              ].includes(playlist.id)
            "
            style="font-weight: 600"
            >Apple Music</span
          >
          <a
            v-else
            :href="`https://music.163.com/#/user/home?id=${playlist.creator.userId}`"
            target="blank"
            >{{ playlist.creator.nickname }}</a
          >
        </div>
        <div class="date-and-count">
          {{ $t('playlist.updatedAt') }}
          {{ playlist.updateTime | formatDate }} · {{ playlist.trackCount }}
          {{ $t('common.songs') }}
        </div>
        <div class="description" @click="toggleFullDescription">
          {{ playlist.description }}
        </div>
        <div class="buttons">
          <ButtonTwoTone icon-class="play" @click.native="playPlaylistByID()">
            {{ $t('common.play') }}
          </ButtonTwoTone>
          <ButtonTwoTone
            v-if="playlist.creator.userId !== data.user.userId"
            :icon-class="playlist.subscribed ? 'heart-solid' : 'heart'"
            :icon-button="true"
            :horizontal-padding="0"
            :color="playlist.subscribed ? 'blue' : 'grey'"
            :text-color="playlist.subscribed ? '#335eea' : ''"
            :background-color="
              playlist.subscribed ? 'var(--color-secondary-bg)' : ''
            "
            @click.native="likePlaylist"
          >
          </ButtonTwoTone>
          <ButtonTwoTone
            icon-class="more"
            :icon-button="true"
            :horizontal-padding="0"
            color="grey"
            @click.native="openMenu"
          >
          </ButtonTwoTone>
        </div>
      </div>
      <div v-if="displaySearchInPlaylist" class="search-box">
        <div class="container" :class="{ active: inputFocus }">
          <svg-icon icon-class="search" />
          <div class="input">
            <input
              v-model.trim="inputSearchKeyWords"
              v-focus
              :placeholder="inputFocus ? '' : $t('playlist.search')"
              @input="inputDebounce()"
              @focus="inputFocus = true"
              @blur="inputFocus = false"
            />
          </div>
        </div>
      </div>
    </div>
    <div
      v-if="specialPlaylistInfo !== undefined"
      class="special-playlist"
      :class="[
        {
          'radar-hero-background':
            isCoverlessSpecialPlaylist,
        },
        isCoverlessSpecialPlaylist ? radarMaskVariant : '',
      ]"
    >
      <div
        class="title"
        :class="[
          specialPlaylistInfo.gradient,
          {
            'radar-mask-title':
              isCoverlessSpecialPlaylist,
          },
          isCoverlessSpecialPlaylist ? radarMaskVariant : '',
        ]"
        :data-title="specialPlaylistInfo.name"
        @click.right="openMenu"
      >
        <!-- <img :src="playlist.coverImgUrl | resizeImage" /> -->
        {{ specialPlaylistInfo.name }}
      </div>
      <div class="subtitle"
        >{{ playlist.englishTitle }} · {{ playlist.updateFrequency }}
      </div>

      <div class="buttons">
        <ButtonTwoTone
          class="play-button"
          icon-class="play"
          color="grey"
          @click.native="playPlaylistByID()"
        >
          {{ $t('common.play') }}
        </ButtonTwoTone>
        <ButtonTwoTone
          v-if="playlist.creator.userId !== data.user.userId"
          :icon-class="playlist.subscribed ? 'heart-solid' : 'heart'"
          :icon-button="true"
          :horizontal-padding="0"
          :color="playlist.subscribed ? 'blue' : 'grey'"
          :text-color="playlist.subscribed ? '#335eea' : ''"
          :background-color="
            playlist.subscribed ? 'var(--color-secondary-bg)' : ''
          "
          @click.native="likePlaylist"
        >
        </ButtonTwoTone>
        <ButtonTwoTone
          icon-class="more"
          :icon-button="true"
          :horizontal-padding="0"
          color="grey"
          @click.native="openMenu"
        >
        </ButtonTwoTone>
      </div>
    </div>

    <div v-if="isLikeSongsPage" class="user-info">
      <h1>
        <img
          class="avatar"
          :src="data.user.avatarUrl | resizeImage"
          loading="lazy"
        />
        {{ data.user.nickname }}{{ $t('library.sLikedSongs') }}
      </h1>
      <div class="search-box-likepage" @click="searchInPlaylist()">
        <div class="container" :class="{ active: inputFocus }">
          <svg-icon icon-class="search" />
          <div class="input" :style="{ width: searchInputWidth }">
            <input
              v-if="displaySearchInPlaylist"
              v-model.trim="inputSearchKeyWords"
              v-focus
              :placeholder="inputFocus ? '' : $t('playlist.search')"
              @input="inputDebounce()"
              @focus="inputFocus = true"
              @blur="inputFocus = false"
            />
          </div>
        </div>
      </div>
    </div>

    <TrackList
      :id="playlist.id"
      :tracks="pagedTracks"
      type="playlist"
      :extra-context-menu-item="
        isUserOwnPlaylist ? ['removeTrackFromPlaylist'] : []
      "
    />
    <PageTabs
      v-model="trackPage"
      :total-pages="trackTotalPages"
      :max-visible-pages="MAX_AUTO_PAGES"
      :show-overflow="hasTrackOverflow"
      id-prefix="playlist-track-page"
    />

    <Modal
      :show="showFullDescription"
      :close="toggleFullDescription"
      :show-footer="false"
      :click-outside-hide="true"
      title="歌单介绍"
      >{{ playlist.description }}</Modal
    >

    <ContextMenu ref="playlistMenu">
      <!-- <div class="item">{{ $t('contextMenu.addToQueue') }}</div> -->
      <div class="item" @click="likePlaylist(true)">{{
        playlist.subscribed
          ? $t('contextMenu.removeFromLibrary')
          : $t('contextMenu.saveToLibrary')
      }}</div>
      <div class="item" @click="searchInPlaylist()">{{
        $t('contextMenu.searchInPlaylist')
      }}</div>
      <template v-if="showPlaylistBackgroundMenu">
        <el-popover
          :visible="showPlaylistBackgroundPopover"
          trigger="manual"
          placement="right-start"
          :offset="4"
          :width="190"
          :show-arrow="false"
          :teleported="true"
          popper-class="aria-context-menu-portal playlist-background-popper"
          @update:visible="showPlaylistBackgroundPopover = $event"
        >
          <template #reference>
            <button
              class="item radar-background-menu-item radar-background-menu-trigger"
              type="button"
              role="menuitem"
              aria-haspopup="menu"
              :aria-expanded="showPlaylistBackgroundPopover"
              @mouseenter="showPlaylistBackgroundPopover = true"
              @focus="showPlaylistBackgroundPopover = true"
              @click.stop="showPlaylistBackgroundPopover = !showPlaylistBackgroundPopover"
              @keydown.right.stop.prevent="focusFirstRadarBackgroundOption"
            >
              <span>更换背景样式</span>
              <span class="radar-background-menu-arrow" aria-hidden="true">›</span>
            </button>
          </template>
          <div class="radar-background-submenu-panel" role="menu">
            <button
              class="item radar-background-menu-item"
              type="button"
              role="menuitem"
              @click="changeRadarBackground"
              >Random</button
            >
            <button
              v-for="style in radarBackgroundStyles"
              :key="style.value"
              class="item radar-background-menu-item"
              :class="{ active: radarMaskVariant === style.value }"
              type="button"
              role="menuitemradio"
              :aria-checked="radarMaskVariant === style.value"
              @click="setRadarBackground(style.value)"
              >{{ style.label }}</button
            >
          </div>
        </el-popover>
      </template>
      <div
        v-if="playlist.creator.userId === data.user.userId"
        class="item"
        @click="editPlaylist"
        >编辑歌单信息</div
      >
      <div
        v-if="playlist.creator.userId === data.user.userId"
        class="item"
        @click="deletePlaylist"
        >删除歌单</div
      >
    </ContextMenu>
  </div>
</template>

<script>
import { mapMutations, mapActions, mapState } from 'vuex';
import NProgress from 'nprogress';
import {
  getPlaylistDetail,
  subscribePlaylist,
  deletePlaylist,
} from '@/api/playlist';
import { getTrackDetail } from '@/api/track';
import { isAccountLoggedIn } from '@/utils/auth';
import nativeAlert from '@/utils/nativeAlert';
import locale from '@/locale';

import ButtonTwoTone from '@/components/ButtonTwoTone.vue';
import ContextMenu from '@/components/ContextMenu.vue';
import { ElPopover } from 'element-plus';
import 'element-plus/es/components/popover/style/css';
import TrackList from '@/components/TrackList.vue';
import Cover from '@/components/Cover.vue';
import Modal from '@/components/Modal.vue';
import PageTabs from '@/components/PageTabs.vue';
import RadarBackgroundEffect from '@/components/RadarBackgroundEffect.vue';

const PAGE_SIZE = 20;
const MAX_AUTO_PAGES = 5;
const playlistPositionMemory = {};

const specialPlaylist = {
  2829816518: {
    name: '欧美私人订制',
    gradient: 'gradient-pink-purple-blue',
  },
  2890490211: {
    name: '助眠鸟鸣声',
    gradient: 'gradient-green',
  },
  5089855855: {
    name: '夜的胡思乱想',
    gradient: 'gradient-moonstone-blue',
  },
  2888212971: {
    name: '全球百大DJ',
    gradient: 'gradient-orange-red',
  },
  2829733864: {
    name: '睡眠伴侣',
    gradient: 'gradient-midnight-blue',
  },
  2829844572: {
    name: '洗澡时听的歌',
    gradient: 'gradient-yellow',
  },
  2920647537: {
    name: '还是会想你',
    gradient: 'gradient-dark-blue-midnight-blue',
  },
  2890501416: {
    name: '助眠白噪声',
    gradient: 'gradient-sky-blue',
  },
  5217150082: {
    name: '摇滚唱片行',
    gradient: 'gradient-yellow-red',
  },
  2829961453: {
    name: '古风音乐大赏',
    gradient: 'gradient-fog',
  },
  4923261701: {
    name: 'Trance',
    gradient: 'gradient-light-red-light-blue ',
  },
  5212729721: {
    name: '欧美点唱机',
    gradient: 'gradient-indigo-pink-yellow',
  },
  3103434282: {
    name: '甜蜜少女心',
    gradient: 'gradient-pink',
  },
  2829896389: {
    name: '日系私人订制',
    gradient: 'gradient-yellow-pink',
  },
  2829779628: {
    name: '运动随身听',
    gradient: 'gradient-orange-red',
  },
  2860654884: {
    name: '独立女声精选',
    gradient: 'gradient-sharp-blue',
  },
  898150: {
    name: '浪漫婚礼专用',
    gradient: 'gradient-pink',
  },
  2638104052: {
    name: '牛奶泡泡浴',
    gradient: 'gradient-fog',
  },
  5317236517: {
    name: '后朋克精选',
    gradient: 'gradient-pink-purple-blue',
  },
  2821115454: {
    name: '一周原创发现',
    gradient: 'gradient-blue-purple',
  },
  2829883282: {
    name: '华语私人雷达',
    gradient: 'gradient-yellow-red',
  },
  3136952023: {
    name: '私人雷达',
    gradient: 'gradient-radar',
  },
};

const RADAR_MASK_VARIANTS = [
  'radar-style-dither',
  'radar-style-terminal',
  'radar-style-aurora',
  'radar-style-pixelsnow',
  'radar-style-plasma',
];

const RADAR_BACKGROUND_STYLES = [
  { value: 'default', label: '默认' },
  { value: 'radar-style-dither', label: 'Dither' },
  { value: 'radar-style-terminal', label: 'Faulty Terminal' },
  { value: 'radar-style-aurora', label: 'Aurora' },
  { value: 'radar-style-pixelsnow', label: 'Pixel Snow' },
  { value: 'radar-style-plasma', label: 'Plasma' },
];

function randomRadarMaskVariant() {
  return RADAR_MASK_VARIANTS[
    Math.floor(Math.random() * RADAR_MASK_VARIANTS.length)
  ];
}

export default {
  name: 'Playlist',
  components: {
    Cover,
    ButtonTwoTone,
    TrackList,
    Modal,
    PageTabs,
    ContextMenu,
    ElPopover,
    RadarBackgroundEffect,
  },
  directives: {
    focus: {
      inserted: function (el) {
        el.focus();
      },
    },
  },
  data() {
    return {
      show: false,
      playlist: {
        id: 0,
        coverImgUrl: '',
        creator: {
          userId: '',
        },
        trackIds: [],
      },
      showFullDescription: false,
      tracks: [],
      loadingMore: false,
      hasMore: false,
      lastLoadedTrackIndex: 9,
      searchKeyWords: '',
      displaySearchInPlaylist: false, // 是否显示搜索框
      searchKeyWords: '', // 搜索使用的关键字
      inputSearchKeyWords: '', // 搜索框中正在输入的关键字
      inputFocus: false,
      trackPage: 1,
      restoringTrackPage: false,
      debounceTimeout: null,
      searchInputWidth: '0px', // 搜索框宽度
      radarMaskVariant: 'default',
      showPlaylistBackgroundPopover: false,
    };
  },
  computed: {
    ...mapState(['player', 'data']),
    isLikeSongsPage() {
      return this.$route.name === 'likedSongs';
    },
    specialPlaylistInfo() {
      return specialPlaylist[this.playlist.id];
    },
    isCoverlessSpecialPlaylist() {
      return this.specialPlaylistInfo !== undefined;
    },
    showPlaylistBackgroundMenu() {
      return Boolean(this.playlist && this.playlist.id);
    },
    hasActivePlaylistBackground() {
      return (
        this.showPlaylistBackgroundMenu &&
        RADAR_MASK_VARIANTS.includes(this.radarMaskVariant)
      );
    },
    isUserOwnPlaylist() {
      return (
        this.playlist.creator.userId === this.data.user.userId &&
        this.playlist.id !== this.data.likedSongPlaylistID
      );
    },
    MAX_AUTO_PAGES() {
      return MAX_AUTO_PAGES;
    },
    filteredTracks() {
      return this.tracks.filter(
        track =>
          (track.name &&
            track.name
              .toLowerCase()
              .includes(this.searchKeyWords.toLowerCase())) ||
          (track.al.name &&
            track.al.name
              .toLowerCase()
              .includes(this.searchKeyWords.toLowerCase())) ||
          track.ar.find(
            artist =>
              artist.name &&
              artist.name
                .toLowerCase()
                .includes(this.searchKeyWords.toLowerCase())
          )
      );
    },
    trackTotalPages() {
      const totalCount = this.searchKeyWords
        ? this.filteredTracks.length
        : this.playlist.trackCount || this.filteredTracks.length;
      return Math.max(1, Math.ceil(totalCount / PAGE_SIZE));
    },
    hasTrackOverflow() {
      const lastVisiblePage =
        Math.min(this.trackTotalPages, this.trackPage + 2) <
        this.trackTotalPages;
      return this.hasMore || lastVisiblePage;
    },
    pagedTracks() {
      const start = (this.trackPage - 1) * PAGE_SIZE;
      return this.filteredTracks.slice(start, start + PAGE_SIZE);
    },
    radarBackgroundStyles() {
      return RADAR_BACKGROUND_STYLES;
    },
  },
  watch: {
    trackPage() {
      this.loadMoreUntilTrackPage();
      this.savePlaylistPosition();
      if (!this.restoringTrackPage) this.scrollToTop();
    },
  },
  created() {
    if (this.$route.name === 'likedSongs') {
      this.loadData(this.data.likedSongPlaylistID);
    } else {
      this.loadData(this.$route.params.id);
    }
    setTimeout(() => {
      if (!this.show) NProgress.start();
    }, 1000);
  },
  beforeRouteLeave(to, from, next) {
    this.savePlaylistPosition();
    next();
  },
  beforeDestroy() {
    this.savePlaylistPosition();
  },
  methods: {
    ...mapMutations(['appendTrackToPlayerList']),
    ...mapActions(['playFirstTrackOnList', 'playTrackOnListByID', 'showToast']),
    playPlaylistByID(trackID = 'first') {
      let trackIDs = this.playlist.trackIds.map(t => t.id);
      this.$store.state.player.replacePlaylist(
        trackIDs,
        this.playlist.id,
        'playlist',
        trackID
      );
    },
    likePlaylist(toast = false) {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      subscribePlaylist({
        id: this.playlist.id,
        t: this.playlist.subscribed ? 2 : 1,
      }).then(data => {
        if (data.code === 200) {
          this.playlist.subscribed = !this.playlist.subscribed;
          if (toast === true)
            this.showToast(
              this.playlist.subscribed ? '已保存到音乐库' : '已从音乐库删除'
            );
        }
        getPlaylistDetail(this.id, true).then(data => {
          this.playlist = data.playlist;
        });
      });
    },
    loadData(id, next = undefined) {
      this.id = id;
      this.restoringTrackPage = true;
      this.trackPage = 1;
      getPlaylistDetail(this.id, true)
        .then(data => {
          this.playlist = data.playlist;
          this.radarMaskVariant = 'default';
          this.tracks = data.playlist.tracks;
          NProgress.done();
          if (next !== undefined) next();
          this.show = true;
          this.lastLoadedTrackIndex = data.playlist.tracks.length - 1;
          this.trackPage = this.savedPlaylistTrackPage();
          return data;
        })
        .then(() => {
          this.loadMoreUntilTrackPage();
        })
        .finally(() => {
          this.$nextTick(() => {
            this.restoringTrackPage = false;
          });
        });
    },
    loadMore(loadNum = PAGE_SIZE) {
      const count = Math.max(0, loadNum);
      if (
        count === 0 ||
        this.lastLoadedTrackIndex + 1 >= this.playlist.trackIds.length
      ) {
        this.loadingMore = false;
        this.hasMore = this.playlist.trackIds.length > this.tracks.length;
        return Promise.resolve();
      }

      let trackIDs = this.playlist.trackIds.filter((t, index) => {
        if (
          index > this.lastLoadedTrackIndex &&
          index <= this.lastLoadedTrackIndex + count
        ) {
          return t;
        }
      });
      trackIDs = trackIDs.map(t => t.id);
      if (trackIDs.length === 0) {
        this.loadingMore = false;
        this.hasMore = false;
        return Promise.resolve();
      }

      this.loadingMore = true;
      return getTrackDetail(trackIDs.join(',')).then(data => {
        this.tracks.push(...data.songs);
        this.lastLoadedTrackIndex += trackIDs.length;
        this.loadingMore = false;
        this.hasMore =
          this.lastLoadedTrackIndex + 1 < this.playlist.trackIds.length;
        this.normalizeTrackPage();
      });
    },
    loadMoreUntilTrackPage() {
      const neededCount = this.trackPage * PAGE_SIZE;
      if (
        this.playlist.trackCount > this.tracks.length &&
        this.tracks.length < neededCount
      ) {
        return this.loadMore(neededCount - this.tracks.length);
      }
      this.hasMore = this.playlist.trackIds.length > this.tracks.length;
      return Promise.resolve();
    },
    openMenu(e) {
      this.showPlaylistBackgroundPopover = false;
      this.$refs.playlistMenu.openMenu(e);
    },
    closeMenu() {
      this.showPlaylistBackgroundPopover = false;
    },
    setRadarBackground(variant) {
      if (
        !this.showPlaylistBackgroundMenu ||
        (variant !== 'default' && !RADAR_MASK_VARIANTS.includes(variant))
      )
        return;
      this.radarMaskVariant = variant;
      this.showPlaylistBackgroundPopover = false;
    },
    changeRadarBackground() {
      if (!this.showPlaylistBackgroundMenu) return;
      let nextVariant = randomRadarMaskVariant();
      if (RADAR_MASK_VARIANTS.length > 1) {
        while (nextVariant === this.radarMaskVariant) {
          nextVariant = randomRadarMaskVariant();
        }
      }
      this.setRadarBackground(nextVariant);
    },
    focusFirstRadarBackgroundOption() {
      this.showPlaylistBackgroundPopover = true;
      this.$nextTick(() => {
        this.$el
          ?.querySelector('.playlist-background-popper .radar-background-menu-item')
          ?.focus();
      });
    },
    deletePlaylist() {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      let confirmation = confirm(`确定要删除歌单 ${this.playlist.name}？`);
      if (confirmation === true) {
        deletePlaylist(this.playlist.id).then(data => {
          if (data.code === 200) {
            nativeAlert(`已删除歌单 ${this.playlist.name}`);
            this.$router.go(-1);
          } else {
            nativeAlert('发生错误');
          }
        });
      }
    },
    editPlaylist() {
      nativeAlert('此功能开发中');
    },
    searchInPlaylist() {
      this.displaySearchInPlaylist =
        !this.displaySearchInPlaylist || this.isLikeSongsPage;
      if (this.displaySearchInPlaylist == false) {
        this.searchKeyWords = '';
        this.inputSearchKeyWords = '';
      } else {
        this.searchInputWidth = '172px';
        this.loadMoreUntilTrackPage();
      }
    },
    removeTrack(trackID) {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      this.tracks = this.tracks.filter(t => t.id !== trackID);
      this.normalizeTrackPage();
    },
    inputDebounce() {
      if (this.debounceTimeout) clearTimeout(this.debounceTimeout);
      this.debounceTimeout = setTimeout(() => {
        this.searchKeyWords = this.inputSearchKeyWords;
        this.trackPage = 1;
        this.normalizeTrackPage();
      }, 600);
    },
    normalizeTrackPage() {
      this.trackPage = Math.min(this.trackPage, this.trackTotalPages);
      if (this.trackPage < 1) this.trackPage = 1;
    },
    scrollToTop() {
      this.$nextTick(() => {
        const main = this.$parent && this.$parent.$refs.main;
        if (main && typeof main.scrollTo === 'function') {
          main.scrollTo({ top: 0, behavior: 'smooth' });
        } else {
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        const scrollbar = this.$parent && this.$parent.$refs.scrollbar;
        if (scrollbar && typeof scrollbar.handleScroll === 'function') {
          scrollbar.handleScroll();
        }
      });
    },
    playlistPositionKey() {
      return this.$route.fullPath;
    },
    savePlaylistPosition() {
      playlistPositionMemory[this.playlistPositionKey()] = {
        trackPage: this.trackPage,
      };
    },
    savedPlaylistTrackPage() {
      const saved = playlistPositionMemory[this.playlistPositionKey()];
      return Math.min(
        this.trackTotalPages,
        Math.max(1, Number(saved && saved.trackPage) || 1)
      );
    },
    toggleFullDescription() {
      this.showFullDescription = !this.showFullDescription;
      if (this.showFullDescription) {
        this.$store.commit('enableScrolling', false);
      } else {
        this.$store.commit('enableScrolling', true);
      }
    },
  },
};
</script>

<style lang="scss" scoped>
.playlist {
  margin-top: 32px;
}

.playlist--special-background,
.playlist--custom-background {
  position: relative;
  min-height: 100vh;
  margin: -32px calc(50% - 50vw) 0;
  padding: 32px calc(50vw - 50%) 1px;
  overflow: hidden;
  isolation: isolate;

  .radar-page-background {
    position: fixed;
    inset: 0;
    z-index: -1;
    width: 100vw;
    height: 100vh;
    min-height: 100vh;
    pointer-events: none;
  }

  .playlist-info,
  .user-info,
  .special-playlist,
  .track-list,
  .tabs {
    position: relative;
    z-index: 1;
  }
}

.playlist-info {
  display: flex;
  margin-bottom: 72px;
  position: relative;
  .info {
    display: flex;
    flex-direction: column;
    justify-content: center;
    flex: 1;
    margin-left: 56px;
    .title {
      font-size: 36px;
      font-weight: 700;
      color: var(--color-text);

      .lock-icon {
        opacity: 0.28;
        color: var(--color-text);
        margin-right: 8px;
        .svg-icon {
          height: 26px;
          width: 26px;
        }
      }
    }
    .artist {
      font-size: 18px;
      opacity: 0.88;
      color: var(--color-text);
      margin-top: 24px;
    }
    .date-and-count {
      font-size: 14px;
      opacity: 0.68;
      color: var(--color-text);
      margin-top: 2px;
    }
    .description {
      font-size: 14px;
      opacity: 0.68;
      color: var(--color-text);
      margin-top: 24px;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 3;
      overflow: hidden;
      cursor: pointer;
      &:hover {
        transition: opacity 0.3s;
        opacity: 0.88;
      }
    }
    .buttons {
      margin-top: 32px;
      display: flex;
      button {
        margin-right: 16px;
      }
    }
  }
}

.special-playlist {
  margin-top: 192px;
  margin-bottom: 128px;
  border-radius: 1.25em;
  text-align: center;

  &.radar-hero-background {
    position: relative;
    box-sizing: border-box;
    width: 100vw;
    min-height: clamp(510px, 48vw, 710px);
    margin: -152px 0 96px 50%;
    padding: clamp(248px, 18vw, 300px) 7vw clamp(78px, 8vw, 124px);
    transform: translateX(-50%);
    border-radius: 0;
    background: transparent;
  }

  &.radar-hero-background .title,
  &.radar-hero-background .subtitle,
  &.radar-hero-background .buttons {
    position: relative;
    z-index: 2;
  }

  @keyframes letterSpacing4 {
    from {
      letter-spacing: 0px;
    }

    to {
      letter-spacing: 4px;
    }
  }

  @keyframes letterSpacing1 {
    from {
      letter-spacing: 0px;
    }

    to {
      letter-spacing: 1px;
    }
  }

  .title {
    position: relative;
    display: inline-block;
    font-size: 84px;
    line-height: 1.05;
    font-weight: 700;
    text-transform: uppercase;

    letter-spacing: 4px;
    animation-duration: 0.8s;
    animation-name: letterSpacing4;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    // background-image: linear-gradient(
    //   225deg,
    //   var(--color-primary),
    //   var(--color-primary)
    // );

    img {
      height: 78px;
      border-radius: 0.125em;
      margin-right: 24px;
    }
  }
  .subtitle {
    font-size: 18px;
    letter-spacing: 1px;
    margin: 28px 0 54px 0;
    animation-duration: 0.8s;
    animation-name: letterSpacing1;
    text-transform: uppercase;
    color: var(--color-text);
  }
  .buttons {
    margin-top: 32px;
    display: flex;
    justify-content: center;
    button {
      margin-right: 16px;
    }
  }
}

.gradient-test {
  background-image: linear-gradient(to left, #92fe9d 0%, #00c9ff 100%);
}

[data-theme='dark'] {
  .gradient-radar {
    background-image: linear-gradient(to left, #92fe9d 0%, #00c9ff 100%);
  }
}

.gradient-radar {
  background-image: linear-gradient(to left, #0ba360 0%, #3cba92 100%);
}

.radar-mask-title {
  isolation: isolate;
  color: rgba(255, 255, 255, 0.56);
  text-shadow: 0 1px 24px rgba(255, 255, 255, 0.26),
    0 12px 48px rgba(0, 0, 0, 0.26);
  background-image: none !important;
  mix-blend-mode: screen;
  -webkit-text-fill-color: rgba(255, 255, 255, 0.56);
}

.radar-mask-title::before,
.radar-mask-title::after {
  content: attr(data-title);
  position: absolute;
  inset: 0;
  pointer-events: none;
  -webkit-text-fill-color: transparent;
  -webkit-background-clip: text;
  background-clip: text;
}

.radar-mask-title::before {
  z-index: -1;
  background-image: radial-gradient(
      circle at 50% 50%,
      rgba(119, 255, 210, 0.72),
      transparent 58%
    ),
    linear-gradient(
      90deg,
      rgba(23, 29, 34, 0),
      rgba(124, 255, 103, 0.64),
      rgba(23, 29, 34, 0)
    );
  filter: blur(18px);
  opacity: 0.34;
  transform: scale(1.055);
}

.radar-mask-title.radar-style-pixelsnow::before {
  background-image: none;
  opacity: 0;
}

.radar-mask-title.radar-style-pixelsnow {
  text-shadow: none;
  mix-blend-mode: normal;
}

.radar-mask-title.radar-style-pixelsnow::after {
  content: none;
}

.radar-mask-title::after {
  z-index: 1;
  background-image: repeating-linear-gradient(
      90deg,
      rgba(255, 255, 255, 0.22) 0 1px,
      transparent 1px 11px
    ),
    linear-gradient(
      112deg,
      transparent 18%,
      rgba(255, 255, 255, 0.82) 48%,
      transparent 74%
    );
  background-size: 72px 100%, 180% 100%;
  background-position: 0 0, -120% 50%;
  mix-blend-mode: screen;
  opacity: 0.16;
  animation: radarTextSheen 4.6s ease-in-out infinite;
}

@keyframes radarHeroAurora {
  0% {
    background-position: 0% 48%, 100% 42%, 0% 50%;
  }

  48% {
    background-position: 58% 38%, 38% 56%, 62% 50%;
  }

  100% {
    background-position: 100% 52%, 0% 44%, 100% 50%;
  }
}

@keyframes radarTextAurora {
  0% {
    background-position: 0% 48%, 100% 42%, 0% 50%;
  }

  48% {
    background-position: 58% 38%, 38% 56%, 62% 50%;
  }

  100% {
    background-position: 100% 52%, 0% 44%, 100% 50%;
  }
}

@keyframes radarTextSheen {
  0%,
  38% {
    background-position: 0 0, -130% 50%;
    opacity: 0.12;
  }

  62% {
    opacity: 0.28;
  }

  100% {
    background-position: 18px 0, 130% 50%;
    opacity: 0.16;
  }
}

@keyframes radarTextGlitch {
  0%,
  100% {
    background-position: 0 0, 0% 50%;
    filter: saturate(1.08) contrast(1.08);
  }

  34% {
    background-position: 9px -6px, 62% 50%;
    filter: saturate(1.28) contrast(1.16);
  }

  58% {
    background-position: -7px 4px, 38% 50%;
  }
}

@keyframes radarTextLightning {
  0%,
  100% {
    background-position: -80% 50%, 0% 50%;
    filter: brightness(1) saturate(1.1);
  }

  48% {
    background-position: 45% 50%, 68% 50%;
    filter: brightness(1.38) saturate(1.22);
  }
}

@keyframes radarTextPixel {
  0% {
    background-position: 0 0, 0 0, 0% 50%;
  }

  100% {
    background-position: 64px 0, 0 64px, 100% 50%;
  }
}

@keyframes radarPixelSnow {
  0% {
    background-position: 0 0, 18px 24px, -28px 10px, 46px -14px, 0 50%;
    filter: brightness(1) saturate(1.04);
  }

  52% {
    background-position: 22px 78px, -18px 86px, 42px 88px, 12px 50px, 0 50%;
    filter: brightness(1.18) saturate(1.16);
  }

  100% {
    background-position: 44px 156px, -54px 148px, 112px 166px, -22px 114px,
      0 50%;
    filter: brightness(1) saturate(1.04);
  }
}

.gradient-blue-purple {
  background-image: linear-gradient(
    45deg,
    #89c4f5 0%,
    #6284ff 42%,
    #ff0000 100%
  );
}

.gradient-sharp-blue {
  background-image: linear-gradient(45deg, #00c6fb 0%, #005bea 100%);
}

.gradient-yellow-pink {
  background-image: linear-gradient(45deg, #f6d365 0%, #fda085 100%);
}

.gradient-pink {
  background-image: linear-gradient(45deg, #ee9ca7 0%, #ffdde1 100%);
}

.gradient-indigo-pink-yellow {
  background-image: linear-gradient(
    43deg,
    #4158d0 0%,
    #c850c0 46%,
    #ffcc70 100%
  );
}

.gradient-light-red-light-blue {
  background-image: linear-gradient(
    225deg,
    hsl(190, 30%, 50%) 0%,
    #081abb 38%,
    #ec3841 58%,
    hsl(13, 99%, 49%) 100%
  );
}

.gradient-fog {
  background: linear-gradient(-180deg, #bcc5ce 0%, #929ead 98%),
    radial-gradient(
      at top left,
      rgba(255, 255, 255, 0.3) 0%,
      rgba(0, 0, 0, 0.3) 100%
    );
  background-blend-mode: screen;
}

.gradient-red {
  background-image: linear-gradient(213deg, #ff0844 0%, #ffb199 100%);
}

.gradient-sky-blue {
  background-image: linear-gradient(147deg, #48c6ef 0%, #6f86d6 100%);
}

.gradient-dark-blue-midnight-blue {
  background-image: linear-gradient(213deg, #09203f 0%, #537895 100%);
}

.gradient-yellow-red {
  background: linear-gradient(147deg, #fec867 0%, #f72c61 100%);
}

.gradient-yellow {
  background: linear-gradient(147deg, #fceb02 0%, #fec401 100%);
}

.gradient-midnight-blue {
  background-image: linear-gradient(-20deg, #2b5876 0%, #4e4376 100%);
}

.gradient-orange-red {
  background-image: linear-gradient(147deg, #ffe53b 0%, #ff2525 74%);
}

.gradient-moonstone-blue {
  background-image: linear-gradient(
    147deg,
    hsl(200, 34%, 8%) 0%,
    hsl(204, 35%, 38%) 50%,
    hsl(200, 34%, 18%) 100%
  );
}

.gradient-pink-purple-blue {
  background-image: linear-gradient(
    to right,
    #ff3cac 0%,
    #784ba0 50%,
    #2b86c5 100%
  ) !important;
}

.gradient-green {
  background-image: linear-gradient(
    90deg,
    #c6f6d5,
    #68d391,
    #38b2ac
  ) !important;
}

.user-info {
  h1 {
    font-size: 42px;
    position: relative;
    color: var(--color-text);
    .avatar {
      height: 44px;
      margin-right: 12px;
      vertical-align: -7px;
      border-radius: 50%;
      border: rgba(0, 0, 0, 0.2);
    }
  }
}

.search-box {
  display: flex;
  position: absolute;
  right: 20px;
  bottom: -55px;
  justify-content: flex-end;
  -webkit-app-region: no-drag;

  .container {
    display: flex;
    align-items: center;
    height: 32px;
    background: var(--color-secondary-bg-for-transparent);
    border-radius: 8px;
    width: 200px;
  }

  .svg-icon {
    height: 15px;
    width: 15px;
    color: var(--color-text);
    opacity: 0.28;
    margin: {
      left: 8px;
      right: 4px;
    }
  }

  input {
    font-size: 16px;
    border: none;
    background: transparent;
    width: 96%;
    font-weight: 600;
    margin-top: -1px;
    color: var(--color-text);
  }

  .active {
    background: var(--color-primary-bg-for-transparent);
    input,
    .svg-icon {
      opacity: 1;
      color: var(--color-primary);
    }
  }
}

[data-theme='dark'] {
  .search-box {
    .active {
      input,
      .svg-icon {
        color: var(--color-text);
      }
    }
  }
}

.search-box-likepage {
  display: flex;
  position: absolute;
  right: 12vw;
  top: 95px;
  justify-content: flex-end;
  -webkit-app-region: no-drag;

  .input {
    transition: all 0.5s;
  }

  .container {
    display: flex;
    align-items: center;
    height: 32px;
    background: var(--color-secondary-bg-for-transparent);
    border-radius: 8px;
  }

  .svg-icon {
    height: 15px;
    width: 15px;
    color: var(--color-text);
    opacity: 0.28;
    margin: {
      left: 8px;
      right: 8px;
    }
  }

  input {
    font-size: 16px;
    border: none;
    background: transparent;
    width: 96%;
    font-weight: 600;
    margin-top: -1px;
    color: var(--color-text);
  }

  .active {
    background: var(--color-primary-bg-for-transparent);
    input,
    .svg-icon {
      opacity: 1;
      color: var(--color-primary);
    }
  }
}

[data-theme='dark'] {
  .search-box-likepage {
    .active {
      input,
      .svg-icon {
        color: var(--color-text);
      }
    }
  }
}

@media (max-width: 1336px) {
  .search-box-likepage {
    right: 8vw;
  }
}
</style>
