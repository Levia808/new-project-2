<template>
  <div class="search-page">
    <div class="search-bar">
      <div class="search-shell">
        <form class="search-field" @submit.prevent="submitSearch">
          <svg-icon icon-class="search" />
          <input
            ref="searchInput"
            v-model.trim="keywordInput"
            type="search"
            :placeholder="$t('nav.search')"
            :aria-label="$t('nav.search')"
            @keydown.enter.prevent="submitSearch"
            @input="onKeywordInput"
            @focus="isInputFocused = true"
            @blur="handleInputBlur"
          />
        </form>

        <transition name="fade-slide">
          <div
            v-if="showSuggestionPanel"
            class="suggestion-panel"
            @mousedown.prevent
            @mouseenter="isSuggestionHovered = true"
            @mouseleave="isSuggestionHovered = false"
          >
            <div v-if="historyKeywords.length" class="suggestion-group">
              <div class="suggestion-title">
                {{ $t('search.history') }}
                <button
                  type="button"
                  class="ghost-button"
                  @click="clearHistory"
                >
                  {{ $t('search.clear') }}
                </button>
              </div>
              <div class="suggestion-tags">
                <button
                  v-for="item in historyKeywords"
                  :key="`history-${item}`"
                  type="button"
                  class="suggestion-tag"
                  @click="applyKeyword(item)"
                >
                  {{ item }}
                </button>
              </div>
            </div>

            <div v-if="hotKeywords.length" class="suggestion-group">
              <div class="suggestion-title">{{ $t('search.hotSearch') }}</div>
              <div class="suggestion-tags">
                <button
                  v-for="item in hotKeywords"
                  :key="`hot-${item}`"
                  type="button"
                  class="suggestion-tag suggestion-tag-hot"
                  @click="applyKeyword(item)"
                >
                  {{ item }}
                </button>
              </div>
            </div>

            <div v-if="suggestKeywords.length" class="suggestion-group">
              <div class="suggestion-title">{{ $t('search.suggestion') }}</div>
              <div class="suggestion-tags">
                <button
                  v-for="item in suggestKeywords"
                  :key="`suggest-${item}`"
                  type="button"
                  class="suggestion-tag suggestion-tag-suggest"
                  @click="applyKeyword(item)"
                >
                  {{ item }}
                </button>
              </div>
            </div>
          </div>
        </transition>
      </div>
    </div>

    <div v-if="!activeKeyword && show" class="empty-state">
      <div class="empty-title">{{ $t('nav.search') }}</div>
      <div class="empty-text">{{ $t('search.searchFor') }}</div>
    </div>

    <template v-else>
      <div v-show="artists.length > 0 || albums.length > 0" class="row">
        <div v-show="artists.length > 0" class="artists">
          <div class="section-title">
            {{ $t('search.artist') }}
            <router-link :to="`/search/${activeKeyword}/artists`">
              {{ $t('home.seeMore') }}
            </router-link>
          </div>
          <CoverRow
            type="artist"
            :column-number="3"
            :items="artists.slice(0, 3)"
            gap="34px 24px"
          />
        </div>

        <div class="albums">
          <div v-show="albums.length > 0" class="section-title">
            {{ $t('search.album') }}
            <router-link :to="`/search/${activeKeyword}/albums`">
              {{ $t('home.seeMore') }}
            </router-link>
          </div>
          <CoverRow
            type="album"
            :items="albums.slice(0, 3)"
            sub-text="artist"
            :column-number="3"
            sub-text-font-size="14px"
            gap="34px 24px"
            :play-button-size="26"
          />
        </div>
      </div>

      <div v-show="tracks.length > 0" class="tracks">
        <div class="section-title">
          {{ $t('search.song') }}
          <router-link :to="`/search/${activeKeyword}/tracks`">
            {{ $t('home.seeMore') }}
          </router-link>
        </div>
        <TrackList :tracks="tracks" type="tracklist" />
      </div>

      <div v-show="musicVideos.length > 0" class="music-videos">
        <div class="section-title">
          {{ $t('search.mv') }}
          <router-link :to="`/search/${activeKeyword}/music-videos`">
            {{ $t('home.seeMore') }}
          </router-link>
        </div>
        <MvRow :mvs="musicVideos.slice(0, 5)" />
      </div>

      <div v-show="playlists.length > 0" class="playlists">
        <div class="section-title">
          {{ $t('search.playlist') }}
          <router-link :to="`/search/${activeKeyword}/playlists`">
            {{ $t('home.seeMore') }}
          </router-link>
        </div>
        <CoverRow
          type="playlist"
          :items="playlists.slice(0, 12)"
          sub-text="title"
          :column-number="6"
          sub-text-font-size="14px"
          gap="34px 24px"
          :play-button-size="26"
        />
      </div>

      <div v-show="activeKeyword && show && !haveResult" class="no-results">
        <div>
          <svg-icon icon-class="search" />
          {{ $t('search.noResult') }}
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapActions } from 'vuex';
import { getTrackDetail } from '@/api/track';
import {
  search as searchApi,
  searchHot,
  searchHotDetail,
  searchSuggest,
} from '@/api/others';
import NProgress from 'nprogress';

import TrackList from '@/components/TrackList.vue';
import MvRow from '@/components/MvRow.vue';
import CoverRow from '@/components/CoverRow.vue';

export default {
  name: 'Search',
  components: {
    TrackList,
    MvRow,
    CoverRow,
  },
  data() {
    return {
      show: false,
      keywordInput: '',
      activeKeyword: '',
      searchSession: 0,
      suggestionSession: 0,
      inputDebounceTimer: null,
      isInputFocused: false,
      isSuggestionHovered: false,
      historyKeywords: [],
      hotKeywords: [],
      suggestKeywords: [],
      tracks: [],
      artists: [],
      albums: [],
      playlists: [],
      musicVideos: [],
    };
  },
  computed: {
    haveResult() {
      return (
        this.tracks.length +
          this.artists.length +
          this.albums.length +
          this.playlists.length +
          this.musicVideos.length >
        0
      );
    },
    showSuggestionPanel() {
      return (
        !this.activeKeyword &&
        (this.isInputFocused || this.keywordInput.length > 0) &&
        (this.historyKeywords.length > 0 ||
          this.hotKeywords.length > 0 ||
          this.suggestKeywords.length > 0)
      );
    },
  },
  watch: {
    '$route.query.q': 'syncFromRoute',
    '$route.params.keywords': 'syncFromRoute',
  },
  created() {
    this.syncFromRoute();
    this.loadSearchHistory();
    this.loadSearchHot();
  },
  mounted() {
    this.focusSearchInput();
  },
  beforeDestroy() {
    clearTimeout(this.inputDebounceTimer);
  },
  methods: {
    ...mapActions(['showToast']),
    syncFromRoute() {
      const nextKeyword = (
        this.$route.query.q ??
        this.$route.params.keywords ??
        ''
      ).toString();
      this.keywordInput = nextKeyword;
      this.activeKeyword = nextKeyword;
      this.resetResults();
      if (nextKeyword.length > 0) {
        this.getData();
      } else {
        this.show = true;
      }
    },
    loadSearchHistory() {
      try {
        this.historyKeywords = JSON.parse(
          localStorage.getItem('searchHistory') || '[]'
        ).filter(Boolean);
      } catch {
        this.historyKeywords = [];
      }
    },
    saveSearchHistory(keyword) {
      const next = [
        keyword,
        ...this.historyKeywords.filter(item => item !== keyword),
      ].slice(0, 10);
      this.historyKeywords = next;
      localStorage.setItem('searchHistory', JSON.stringify(next));
    },
    clearHistory() {
      this.historyKeywords = [];
      localStorage.removeItem('searchHistory');
    },
    async loadSearchHot() {
      try {
        const result = await searchHot();
        const hotList = result?.result?.hots ?? result?.hots ?? [];
        this.hotKeywords = hotList
          .map(item => item.first || item.searchWord || item.keyword || item)
          .filter(Boolean)
          .slice(0, 8);

        if (!this.hotKeywords.length) {
          const detail = await searchHotDetail();
          this.hotKeywords = (detail?.data || detail?.result || [])
            .map(item => item.searchWord || item.word || item.keyword || item)
            .filter(Boolean)
            .slice(0, 8);
        }
      } catch (error) {
        console.warn('[search] failed to load hot keywords', error);
      }
    },
    async loadSearchSuggest(keyword) {
      const session = ++this.suggestionSession;
      if (!keyword) {
        this.suggestKeywords = [];
        return;
      }
      try {
        const result = await searchSuggest({ keywords: keyword });
        if (session !== this.suggestionSession) return;
        const data = result?.result || result || {};
        const matches = [
          ...(data?.songs || []).map(item => item.name),
          ...(data?.albums || []).map(item => item.name),
          ...(data?.artists || []).map(item => item.name),
          ...(data?.playlists || []).map(item => item.name),
          ...(data?.mvs || []).map(item => item.name),
        ]
          .filter(Boolean)
          .filter((item, index, list) => list.indexOf(item) === index)
          .slice(0, 8);
        this.suggestKeywords = matches;
      } catch (error) {
        if (session !== this.suggestionSession) return;
        this.suggestKeywords = [];
        console.warn('[search] failed to load suggestions', error);
      }
    },
    onKeywordInput() {
      clearTimeout(this.inputDebounceTimer);
      this.inputDebounceTimer = setTimeout(() => {
        this.loadSearchSuggest(this.keywordInput.trim());
      }, 180);
    },
    handleInputBlur() {
      this.isInputFocused = false;
      setTimeout(() => {
        if (!this.isInputFocused && !this.isSuggestionHovered) {
          this.suggestKeywords = [];
        }
      }, 120);
    },
    applyKeyword(keyword) {
      this.keywordInput = keyword;
      this.$refs.searchInput?.focus();
      this.submitSearch();
    },
    focusSearchInput() {
      this.$nextTick(() => {
        if (this.$refs.searchInput) {
          this.$refs.searchInput.focus();
        }
      });
    },
    resetResults() {
      this.show = false;
      this.tracks = [];
      this.artists = [];
      this.albums = [];
      this.playlists = [];
      this.musicVideos = [];
    },
    submitSearch() {
      const nextKeyword = this.keywordInput.trim();
      if (!nextKeyword) {
        this.$router.replace({ name: 'search' });
        this.resetResults();
        this.show = true;
        this.suggestKeywords = [];
        return;
      }
      this.saveSearchHistory(nextKeyword);
      this.suggestKeywords = [];
      if (
        nextKeyword === this.activeKeyword &&
        this.$route.name === 'search' &&
        this.$route.query.q === nextKeyword
      ) {
        return;
      }
      this.$router.replace({ name: 'search', query: { q: nextKeyword } });
    },
    normalizeSearchPayload(response) {
      if (!response || typeof response !== 'object') return undefined;
      return (
        response.result ||
        response.data?.result ||
        response.data ||
        response
      );
    },
    async search(type = 'all') {
      const typeTable = {
        all: 1018,
        musicVideos: 1004,
        tracks: 1,
        albums: 10,
        artists: 100,
        playlists: 1000,
      };
      try {
        const result = await searchApi({
          keywords: this.activeKeyword,
          type: typeTable[type],
          limit: 16,
        });
        return { result: this.normalizeSearchPayload(result), type };
      } catch (error) {
        const message =
          error?.response?.data?.msg ||
          error?.response?.data?.message ||
          error?.message ||
          String(error);
        this.showToast(message);
        return { type, result: undefined };
      }
    },
    async getData() {
      const session = ++this.searchSession;
      const keyword = this.activeKeyword;
      if (!keyword) {
        this.show = true;
        return;
      }

      setTimeout(() => {
        if (!this.show) NProgress.start();
      }, 1000);

      const requests = await Promise.all([
        this.search('artists'),
        this.search('albums'),
        this.search('tracks'),
        this.search('musicVideos'),
        this.search('playlists'),
      ]);

      if (session !== this.searchSession) return;

      requests.forEach(result => {
        if (!result || result.result === undefined) return;
        const payload = result.result;
        switch (result.type) {
          case 'musicVideos':
            this.musicVideos = payload.mvs ?? [];
            break;
          case 'artists':
            this.artists = payload.artists ?? [];
            break;
          case 'albums':
            this.albums = payload.albums ?? [];
            break;
          case 'tracks':
            this.tracks = payload.songs ?? [];
            break;
          case 'playlists':
            this.playlists = payload.playlists ?? [];
            break;
        }
      });

      if (this.tracks.length > 0) {
        await this.getTracksDetail(session);
      }

      if (session !== this.searchSession) return;
      NProgress.done();
      this.show = true;
    },
    async getTracksDetail(session) {
      const trackIDs = this.tracks.map(t => t.id);
      if (trackIDs.length === 0) return;
      const result = await getTrackDetail(trackIDs.join(','));
      if (session !== this.searchSession) return;
      this.tracks = result?.songs || [];
    },
  },
};
</script>

<style lang="scss" scoped>
.search-page {
  padding-top: 24px;
}

.search-bar {
  display: flex;
  justify-content: center;
  margin-bottom: 28px;
}

.search-shell {
  position: relative;
  width: min(720px, 100%);
}

.search-field {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 48px;
  padding: 0 18px;
  border-radius: var(--radius-lg, 16px);
  background: var(--color-surface);
  border: 1px solid var(--color-border-hairline);
  box-shadow: var(--shadow-sm);
  transition: border-color var(--motion-dur-hover, 130ms) ease,
    box-shadow var(--motion-dur-hover, 130ms) ease;

  &:focus-within {
    border-color: var(--color-primary);
    box-shadow: 0 0 0 3px var(--color-primary-bg), var(--shadow-md);
  }
}

.search-field .svg-icon {
  position: relative;
  z-index: 1;
  width: 18px;
  height: 18px;
  color: var(--color-secondary);
  flex: none;
}

.search-field input {
  position: relative;
  z-index: 1;
  flex: 1;
  min-width: 0;
  margin-left: 12px;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--color-text);
  font-size: 15px;
  font-weight: 520;
}

.search-field input::placeholder {
  color: var(--color-secondary);
  opacity: 0.85;
}

.suggestion-panel {
  position: absolute;
  top: calc(100% + 10px);
  left: 0;
  right: 0;
  z-index: 20;
  padding: 16px 18px;
  background: var(--color-surface);
  border: 1px solid var(--color-border-hairline);
  border-radius: var(--radius-lg, 16px);
  box-shadow: var(--shadow-lg);
}

.suggestion-group + .suggestion-group {
  margin-top: 16px;
}

.suggestion-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 660;
  color: var(--color-secondary);
}

.suggestion-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.suggestion-tag {
  height: 32px;
  padding: 0 13px;
  border: 1px solid var(--color-border-hairline);
  border-radius: 999px;
  background: var(--color-surface-subtle);
  color: var(--color-text);
  font-size: 13px;
  font-weight: 540;
  cursor: pointer;
  transition: background var(--motion-dur-hover, 130ms) ease,
    border-color var(--motion-dur-hover, 130ms) ease;
}

.suggestion-tag:hover {
  background: var(--color-surface-hover);
  border-color: var(--color-border-subtle);
}

.suggestion-tag-hot {
  background: var(--color-primary-bg);
  color: var(--color-primary);
  border-color: transparent;
}

.suggestion-tag-suggest {
  background: var(--color-surface-subtle);
}

.ghost-button {
  border: 0;
  background: transparent;
  color: var(--color-secondary);
  font-size: 12px;
  cursor: pointer;
  &:hover {
    color: var(--color-primary);
  }
}

.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.fade-slide-enter,
.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

.empty-state {
  padding: 72px 0 12px;
  text-align: center;
  color: var(--color-text);
  opacity: 0.42;
}

.empty-title {
  margin-bottom: 8px;
  font-size: 32px;
  font-weight: 700;
}

.empty-text {
  font-size: 14px;
}

.section-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  color: var(--color-text);
  font-size: 22px;
  font-weight: 600;
  opacity: 0.88;
}

.section-title a {
  font-size: 13px;
  font-weight: 600;
  opacity: 0.68;
}

.row {
  display: flex;
  flex-wrap: wrap;
  margin-top: 8px;
}

.artists {
  flex: 1;
  margin-right: 8rem;
}

.albums {
  flex: 1;
}

.tracks,
.music-videos,
.playlists {
  margin-top: 46px;
}

.no-results {
  position: absolute;
  top: 64px;
  right: 0;
  left: 0;
  bottom: 64px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text);
  font-size: 24px;
  opacity: 0.38;
}

.no-results div {
  display: flex;
  align-items: center;
}

.no-results .svg-icon {
  width: 24px;
  height: 24px;
  margin-right: 16px;
}
</style>
