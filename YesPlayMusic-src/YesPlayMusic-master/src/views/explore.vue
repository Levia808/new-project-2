<template>
  <div class="explore-page">
    <h1>{{ $t('explore.explore') }}</h1>
    <div class="buttons">
      <div
        v-for="category in settings.enabledPlaylistCategories"
        :key="category"
        class="button"
        :class="{ active: category === activeCategory && !showCatOptions }"
        @click="goToCategory(category)"
      >
        {{ category }}
      </div>
      <div
        class="button more"
        :class="{ active: showCatOptions }"
        @click="showCatOptions = !showCatOptions"
      >
        <svg-icon icon-class="more"></svg-icon>
      </div>
    </div>

    <div v-show="showCatOptions" class="panel">
      <div v-for="bigCat in allBigCats" :key="bigCat" class="big-cat">
        <div class="name">{{ bigCat }}</div>
        <div class="cats">
          <div
            v-for="cat in getCatsByBigCat(bigCat)"
            :key="cat.name"
            class="cat"
            :class="{
              active: settings.enabledPlaylistCategories.includes(cat.name),
            }"
            @click="toggleCat(cat.name)"
            ><span>{{ cat.name }}</span></div
          >
        </div>
      </div>
    </div>

    <div class="playlists">
      <CoverRow
        type="playlist"
        :items="pagedPlaylists"
        :sub-text="subText"
        :show-play-button="true"
        :show-play-count="activeCategory !== '排行榜' ? true : false"
        :image-size="activeCategory !== '排行榜' ? 512 : 1024"
      />
    </div>
    <PageTabs
      v-model="playlistPage"
      :total-pages="playlistTotalPages"
      :max-visible-pages="MAX_AUTO_PAGES"
      :show-overflow="hasPlaylistOverflow"
      id-prefix="explore-playlist-page"
    />
  </div>
</template>

<script>
import { mapState, mapMutations } from 'vuex';
import NProgress from 'nprogress';
import { topPlaylist, highQualityPlaylist, toplists } from '@/api/playlist';
import { playlistCategories } from '@/utils/staticData';
import { getRecommendPlayList } from '@/utils/playList';

import CoverRow from '@/components/CoverRow.vue';
import PageTabs from '@/components/PageTabs.vue';
import SvgIcon from '@/components/SvgIcon.vue';

const PAGE_SIZE = 20;
const MAX_AUTO_PAGES = 5;
const MAX_DUPLICATE_PAGE_RETRIES = 2;

export default {
  name: 'Explore',
  components: {
    CoverRow,
    PageTabs,
    SvgIcon,
  },
  beforeRouteUpdate(to, from, next) {
    this.hasMore = true;
    this.playlists = [];
    this.offset = 1;
    this.playlistPage = 1;
    this.duplicatePageRetries = 0;
    this.activeCategory = to.query.category;
    this.getPlaylist();
    next();
  },
  data() {
    return {
      show: false,
      playlists: [],
      activeCategory: '全部',
      loadingMore: false,
      hasMore: true,
      playlistPage: 1,
      duplicatePageRetries: 0,
      allBigCats: ['语种', '风格', '场景', '情感', '主题'],
      showCatOptions: false,
    };
  },
  computed: {
    ...mapState(['settings']),
    MAX_AUTO_PAGES() {
      return MAX_AUTO_PAGES;
    },
    subText() {
      if (this.activeCategory === '排行榜') return 'updateFrequency';
      if (this.activeCategory === '推荐歌单') return 'copywriter';
      return 'none';
    },
    playlistTotalPages() {
      const loadedPages = Math.ceil(this.playlists.length / PAGE_SIZE);
      return Math.max(1, loadedPages + (this.hasMore ? 1 : 0));
    },
    hasPlaylistOverflow() {
      return this.hasMore;
    },
    pagedPlaylists() {
      const start = (this.playlistPage - 1) * PAGE_SIZE;
      return this.playlists.slice(start, start + PAGE_SIZE);
    },
  },
  watch: {
    playlistPage() {
      this.loadMoreUntilPlaylistPage();
      this.scrollToTop();
    },
  },
  activated() {
    this.loadData();
    this.$parent.$refs.scrollbar.restorePosition();
  },
  methods: {
    ...mapMutations(['togglePlaylistCategory']),
    loadData() {
      setTimeout(() => {
        if (!this.show) NProgress.start();
      }, 1000);
      const queryCategory = this.$route.query.category;
      if (queryCategory === undefined) {
        this.playlists = [];
        this.playlistPage = 1;
        this.duplicatePageRetries = 0;
        this.activeCategory = '全部';
      } else {
        this.activeCategory = queryCategory;
      }
      this.getPlaylist();
    },
    goToCategory(Category) {
      this.showCatOptions = false;
      this.$router.push({ name: 'explore', query: { category: Category } });
    },
    getUniquePlaylistItems(playlists) {
      const seen = new Set(this.playlists.map(item => item.id));
      return (playlists || []).filter(item => {
        if (!item || seen.has(item.id)) return false;
        seen.add(item.id);
        return true;
      });
    },
    updatePlaylist(playlists) {
      const uniquePlaylists = this.getUniquePlaylistItems(playlists);
      this.playlists.push(...uniquePlaylists);
      if (uniquePlaylists.length > 0) {
        this.duplicatePageRetries = 0;
      } else if (this.hasMore) {
        this.duplicatePageRetries += 1;
      }
      this.playlistPage = Math.min(this.playlistPage, this.playlistTotalPages);
      this.loadingMore = false;
      NProgress.done();
      this.show = true;
      return this.loadMoreUntilPlaylistPage(uniquePlaylists.length);
    },
    getPlaylist() {
      this.loadingMore = true;
      if (this.activeCategory === '推荐歌单') {
        return this.getRecommendPlayList();
      }
      if (this.activeCategory === '精品歌单') {
        return this.getHighQualityPlaylist();
      }
      if (this.activeCategory === '排行榜') {
        return this.getTopLists();
      }
      return this.getTopPlayList();
    },
    getRecommendPlayList() {
      getRecommendPlayList(100, true).then(list => {
        this.playlists = [];
        this.playlistPage = 1;
        this.duplicatePageRetries = 0;
        this.hasMore = false;
        this.updatePlaylist(list);
      });
    },
    getHighQualityPlaylist() {
      let playlists = this.playlists;
      let before =
        playlists.length !== 0 ? playlists[playlists.length - 1].updateTime : 0;
      highQualityPlaylist({ limit: 50, before }).then(data => {
        this.hasMore = data.more;
        this.updatePlaylist(data.playlists);
      });
    },
    getTopLists() {
      toplists().then(data => {
        this.playlists = [];
        this.playlistPage = 1;
        this.duplicatePageRetries = 0;
        this.hasMore = false;
        this.updatePlaylist(data.list);
      });
    },
    getTopPlayList() {
      topPlaylist({
        cat: this.activeCategory,
        offset: this.playlists.length,
      }).then(data => {
        this.hasMore = data.more;
        this.updatePlaylist(data.playlists);
      });
    },
    loadMoreUntilPlaylistPage(loadedCount = 1) {
      const neededCount = this.playlistPage * PAGE_SIZE;
      if (
        loadedCount > 0 &&
        this.hasMore &&
        this.playlists.length < neededCount
      ) {
        return this.getPlaylist();
      }
      if (
        loadedCount === 0 &&
        this.hasMore &&
        this.duplicatePageRetries <= MAX_DUPLICATE_PAGE_RETRIES
      ) {
        return this.getPlaylist();
      }
      return undefined;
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
    getCatsByBigCat(name) {
      return playlistCategories.filter(c => c.bigCat === name);
    },
    toggleCat(name) {
      this.togglePlaylistCategory(name);
    },
  },
};
</script>

<style lang="scss" scoped>
h1 {
  color: var(--color-text);
  font-size: 56px;
}
.buttons {
  display: flex;
  flex-wrap: wrap;
}
.button {
  user-select: none;
  cursor: pointer;
  padding: 8px 16px;
  margin: 10px 16px 6px 0;
  display: flex;
  justify-content: center;
  align-items: center;
  font-weight: 600;
  font-size: 18px;
  border-radius: 10px;
  background-color: var(--color-secondary-bg);
  color: var(--color-secondary);
  transition: 0.2s;

  &:hover {
    background-color: var(--color-primary-bg);
    color: var(--color-primary);
  }
}
.button.active {
  background-color: var(--color-primary-bg);
  color: var(--color-primary);
}
.panel {
  margin-top: 10px;
  background: var(--color-secondary-bg);
  border-radius: 10px;
  padding: 8px;
  color: var(--color-text);

  .big-cat {
    display: flex;
    margin-bottom: 32px;
  }

  .name {
    font-size: 24px;
    font-weight: 700;
    opacity: 0.68;
    margin-left: 24px;
    min-width: 54px;
    height: 26px;
    margin-top: 8px;
  }
  .cats {
    margin-left: 24px;
    display: flex;
    flex-wrap: wrap;
  }
  .cat {
    user-select: none;
    margin: 4px 0px 0 0;
    display: flex;
    // justify-content: center;
    align-items: center;
    font-weight: 500;
    font-size: 16px;
    transition: 0.2s;
    min-width: 98px;

    span {
      display: flex;
      justify-content: center;
      align-items: center;
      cursor: pointer;
      padding: 6px 12px;
      height: 26px;
      border-radius: 10px;
      opacity: 0.88;
      &:hover {
        opacity: 1;
        background-color: var(--color-primary-bg);
        color: var(--color-primary);
      }
    }
  }
  .cat.active {
    color: var(--color-primary);
  }
}

.playlists {
  margin-top: 24px;
}

.button.more {
  .svg-icon {
    height: 24px;
    width: 24px;
  }
}
</style>
