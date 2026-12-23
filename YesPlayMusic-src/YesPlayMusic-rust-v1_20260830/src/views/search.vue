<template>
  <div class="search-page" :aria-busy="loading ? 'true' : 'false'">
    <div class="search-bar">
      <div class="search-shell">
        <form class="search-field" @submit.prevent="submitSearch">
          <button
            type="submit"
            class="search-icon-button"
            :aria-label="$t('nav.search')"
          >
            <svg-icon icon-class="search" />
          </button>
          <input
            ref="searchInput"
            v-model.trim="keywordInput"
            type="search"
            :placeholder="$t('nav.search')"
            :aria-label="$t('nav.search')"
            @keydown.enter="submitSearch"
            @keydown.esc.prevent="dismissSuggestions"
            @compositionstart="isComposing = true"
            @compositionend="endComposition"
            @input="onKeywordInput"
            @focus="isInputFocused = true"
            @blur="handleInputBlur"
          />
          <button
            v-if="keywordInput"
            type="button"
            class="search-icon-button"
            :aria-label="$t('search.clear')"
            @click="clearSearch"
          >
            <svg-icon icon-class="x" />
          </button>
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

    <div v-if="loading" class="search-status" role="status">
      {{ $t('search.loading') }}
    </div>
    <div v-if="failedTypes.length" class="search-status" role="alert">
      <span>{{
        $t(haveResult ? 'search.partialFailure' : 'search.failed')
      }}</span>
      <button
        type="button"
        class="search-icon-button"
        :disabled="loading"
        :aria-label="$t('search.retry')"
        :title="$t('search.retry')"
        @click="getData"
      >
        <svg-icon icon-class="repeat" />
      </button>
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
            <router-link :to="searchTypeRoute('artists')">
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
            <router-link :to="searchTypeRoute('albums')">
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
          <router-link :to="searchTypeRoute('tracks')">
            {{ $t('home.seeMore') }}
          </router-link>
        </div>
        <TrackList :tracks="tracks" type="tracklist" />
      </div>

      <div v-show="musicVideos.length > 0" class="music-videos">
        <div class="section-title">
          {{ $t('search.mv') }}
          <router-link :to="searchTypeRoute('music-videos')">
            {{ $t('home.seeMore') }}
          </router-link>
        </div>
        <MvRow :mvs="musicVideos.slice(0, 5)" />
      </div>

      <div v-show="playlists.length > 0" class="playlists">
        <div class="section-title">
          {{ $t('search.playlist') }}
          <router-link :to="searchTypeRoute('playlists')">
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

      <div
        v-if="activeKeyword && show && !haveResult && !failedTypes.length"
        class="no-results"
        role="status"
      >
        <div>
          <svg-icon icon-class="search" />
          {{ $t('search.noResult') }}
        </div>
      </div>
    </template>
  </div>
</template>

<script>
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
      loading: false,
      failedTypes: [],
      isComposing: false,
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
        this.isInputFocused &&
        (!this.activeKeyword || this.keywordInput !== this.activeKeyword) &&
        (this.historyKeywords.length > 0 ||
          this.hotKeywords.length > 0 ||
          this.suggestKeywords.length > 0)
      );
    },
  },
  created() {
    this.syncFromRoute();
    this.loadSearchHistory();
    this.loadSearchHot();
  },
  mounted() {
    this.focusSearchInput();
  },
  activated() {
    this.keywordInput = this.activeKeyword;
    this.loadSearchHistory();
    this.focusSearchInput();
    if (this.activeKeyword && !this.show && !this.loading) this.getData();
  },
  deactivated() {
    this.cancelSearch();
  },
  beforeDestroy() {
    this.cancelSearch();
  },
  methods: {
    cancelSearch() {
      this.searchSession++;
      this.loading = false;
      this.isComposing = false;
      this.dismissSuggestions();
      NProgress.done();
    },
    searchTypeRoute(type) {
      return {
        name: 'searchType',
        params: { keywords: this.activeKeyword, type },
      };
    },
    syncFromRoute() {
      const nextKeyword = (
        this.$route.query.q ??
        this.$route.params.keywords ??
        ''
      )
        .toString()
        .trim();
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
        const history = JSON.parse(
          localStorage.getItem('searchHistory') || '[]'
        );
        this.historyKeywords = Array.isArray(history)
          ? history
              .filter(item => typeof item === 'string' && item.trim())
              .slice(0, 10)
          : [];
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
      try {
        localStorage.setItem('searchHistory', JSON.stringify(next));
      } catch (error) {
        console.warn('[search] failed to save history', error);
      }
    },
    clearHistory() {
      this.historyKeywords = [];
      try {
        localStorage.removeItem('searchHistory');
      } catch (error) {
        console.warn('[search] failed to clear history', error);
      }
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
    dismissSuggestions() {
      clearTimeout(this.inputDebounceTimer);
      this.suggestionSession++;
      this.suggestKeywords = [];
      this.isInputFocused = false;
    },
    endComposition() {
      this.isComposing = false;
      this.onKeywordInput();
    },
    onKeywordInput() {
      this.dismissSuggestions();
      this.isInputFocused = true;
      if (this.isComposing || !this.keywordInput.trim()) return;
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
    clearSearch() {
      this.keywordInput = '';
      this.submitSearch();
      this.focusSearchInput();
    },
    submitSearch(event) {
      if (this.isComposing || event?.isComposing || event?.keyCode === 229)
        return;
      event?.preventDefault();
      const nextKeyword = this.keywordInput.trim();
      this.dismissSuggestions();
      if (!nextKeyword) {
        if (this.activeKeyword) this.$router.push({ name: 'search' });
        return;
      }
      this.saveSearchHistory(nextKeyword);
      this.suggestKeywords = [];
      if (
        nextKeyword === this.activeKeyword &&
        this.$route.name === 'search' &&
        this.$route.query.q === nextKeyword
      ) {
        this.getData();
        return;
      }
      this.$router.push({ name: 'search', query: { q: nextKeyword } });
    },
    normalizeSearchPayload(response) {
      if (!response || typeof response !== 'object') return undefined;
      return (
        response.result || response.data?.result || response.data || response
      );
    },
    async search(type, keyword) {
      const typeTable = {
        all: 1018,
        musicVideos: 1004,
        tracks: 1,
        albums: 10,
        artists: 100,
        playlists: 1000,
      };
      const result = await searchApi({
        keywords: keyword,
        type: typeTable[type],
        limit: 16,
      });
      return this.normalizeSearchPayload(result);
    },
    async getData() {
      if (this.loading) return;
      const session = ++this.searchSession;
      const keyword = this.activeKeyword;
      if (!keyword) {
        this.show = true;
        return;
      }

      this.loading = true;
      this.show = false;
      this.failedTypes = [];
      NProgress.start();
      const resultKeys = {
        artists: 'artists',
        albums: 'albums',
        tracks: 'songs',
        musicVideos: 'mvs',
        playlists: 'playlists',
      };
      await Promise.all(
        Object.keys(resultKeys).map(async type => {
          try {
            const payload = await this.search(type, keyword);
            if (session !== this.searchSession) return;
            this[type] = payload[resultKeys[type]] || [];
          } catch (error) {
            if (session !== this.searchSession) return;
            this.failedTypes.push(type);
            console.warn(`[search] ${type} request failed`, error.message);
          }
        })
      );

      if (session !== this.searchSession) return;
      NProgress.done();
      this.loading = false;
      this.show = true;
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
  --search-beam-strength: 1;
  --search-beam-radius: 999px;
  --search-beam-size: 2px;
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 52px;
  padding: 0 18px;
  overflow: hidden;
  border-radius: var(--search-beam-radius);
  background: linear-gradient(
    180deg,
    rgba(43, 46, 53, 0.88),
    rgba(25, 28, 34, 0.84)
  );
  border: 1px solid rgba(255, 255, 255, 0.08);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.04),
    0 18px 46px rgba(0, 0, 0, 0.28);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}

.search-field::before,
.search-field::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
}

.search-field::before {
  z-index: 0;
  opacity: calc(var(--search-beam-strength) * 0.56);
  background: radial-gradient(
      circle at 18% 52%,
      rgba(255, 255, 255, 0.22),
      transparent 34%
    ),
    radial-gradient(
      circle at 82% 42%,
      rgba(190, 190, 196, 0.34),
      transparent 38%
    );
  filter: blur(18px);
}

.search-field::after {
  z-index: 0;
  padding: var(--search-beam-size);
  opacity: var(--search-beam-strength);
  background: conic-gradient(
    from var(--search-beam-angle),
    transparent 0deg,
    transparent 72deg,
    rgba(255, 255, 255, 0.12) 104deg,
    rgba(255, 255, 255, 0.9) 138deg,
    rgba(172, 172, 180, 0.82) 174deg,
    rgba(255, 255, 255, 0.22) 212deg,
    transparent 252deg,
    transparent 360deg
  );
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  mask-composite: exclude;
  animation: searchBorderBeam 5.6s linear infinite;
}

.search-field .svg-icon {
  position: relative;
  z-index: 1;
  width: 18px;
  height: 18px;
  opacity: 0.58;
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
  font-size: 16px;
}

.search-field input::placeholder {
  color: rgba(255, 255, 255, 0.36);
}

@property --search-beam-angle {
  syntax: '<angle>';
  inherits: false;
  initial-value: 0deg;
}

@keyframes searchBorderBeam {
  to {
    --search-beam-angle: 360deg;
  }
}

.suggestion-panel {
  position: absolute;
  top: calc(100% + 12px);
  left: 0;
  right: 0;
  z-index: 20;
  padding: 0;
  background: transparent;
  border: 0;
  box-shadow: none;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
}

.suggestion-group + .suggestion-group {
  margin-top: 18px;
}

.suggestion-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  font-size: 13px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.72);
}

.suggestion-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.suggestion-tag {
  height: 34px;
  padding: 0 14px;
  border: 0;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  color: rgba(255, 255, 255, 0.9);
  font-size: 13px;
  cursor: pointer;
}

.suggestion-tag:hover {
  background: rgba(255, 255, 255, 0.12);
}

.suggestion-tag-hot {
  background: rgba(66, 133, 244, 0.14);
}

.suggestion-tag-suggest {
  background: rgba(255, 255, 255, 0.08);
}

.ghost-button {
  border: 0;
  background: transparent;
  color: rgba(255, 255, 255, 0.52);
  font-size: 12px;
  cursor: pointer;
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
  min-height: 240px;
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

.search-icon-button {
  position: relative;
  z-index: 1;
  display: inline-flex;
  flex: 0 0 32px;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  color: var(--color-text);
  background: transparent;
  cursor: pointer;
  .svg-icon {
    width: 18px;
    height: 18px;
  }
  &:hover {
    background: var(--color-secondary-bg-for-transparent);
  }
  &:focus-visible {
    outline: 2px solid var(--color-primary);
  }
  &:disabled {
    opacity: 0.4;
    cursor: default;
  }
}

.search-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 40px;
  color: var(--color-text);
  font-size: 14px;
}

.search-field input::-webkit-search-cancel-button {
  display: none;
}
</style>
