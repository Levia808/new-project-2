<template>
  <div class="search" :aria-busy="loading ? 'true' : 'false'">
    <h1>
      <span>{{ $t('search.searchFor') }} {{ typeNameTable[type] }}</span> "{{
        keywords
      }}"
    </h1>

    <div v-if="type === 'artists'">
      <CoverRow type="artist" :items="result" :column-number="6" />
    </div>
    <div v-if="type === 'albums'">
      <CoverRow
        type="album"
        :items="result"
        sub-text="artist"
        sub-text-font-size="14px"
      />
    </div>
    <div v-if="type === 'tracks'">
      <TrackList
        :tracks="result"
        type="playlist"
        dbclick-track-func="playAList"
      />
    </div>
    <div v-if="type === 'musicVideos'">
      <MvRow :mvs="result" />
    </div>
    <div v-if="type === 'playlists'">
      <CoverRow type="playlist" :items="result" sub-text="title" />
    </div>

    <div v-if="loading" class="search-status" role="status">{{
      $t('search.loading')
    }}</div>
    <div v-if="failed" class="search-status" role="alert">{{
      $t('search.failed')
    }}</div>
    <div
      v-if="show && !result.length && !failed"
      class="search-status"
      role="status"
      >{{ $t('search.noResult') }}</div
    >
    <div class="load-more">
      <ButtonTwoTone
        v-if="failed"
        color="grey"
        :disabled="loading"
        @click.native="fetchData"
        >{{ $t('search.retry') }}</ButtonTwoTone
      >
      <ButtonTwoTone
        v-else-if="hasMore && !loading"
        color="grey"
        @click.native="fetchData"
        >{{ $t('explore.loadMore') }}</ButtonTwoTone
      >
    </div>
  </div>
</template>

<script>
import { search } from '@/api/others';
import locale from '@/locale';
import { camelCase } from 'change-case';
import NProgress from 'nprogress';

import TrackList from '@/components/TrackList.vue';
import MvRow from '@/components/MvRow.vue';
import CoverRow from '@/components/CoverRow.vue';
import ButtonTwoTone from '@/components/ButtonTwoTone.vue';

export default {
  name: 'Search',
  components: {
    TrackList,
    MvRow,
    CoverRow,
    ButtonTwoTone,
  },
  data() {
    return {
      show: false,
      result: [],
      hasMore: true,
      loading: false,
      failed: false,
      offset: 0,
      requestSession: 0,
    };
  },
  computed: {
    keywords() {
      return this.$route.params.keywords;
    },
    type() {
      return camelCase(this.$route.params.type);
    },
    typeNameTable() {
      return {
        musicVideos: locale.t('search.mv'),
        tracks: locale.t('search.song'),
        albums: locale.t('search.album'),
        artists: locale.t('search.artist'),
        playlists: locale.t('search.playlist'),
      };
    },
  },
  created() {
    this.fetchData();
  },
  activated() {
    if (!this.show && !this.loading) this.fetchData();
  },
  deactivated() {
    this.cancelSearch();
  },
  beforeDestroy() {
    this.cancelSearch();
  },
  methods: {
    cancelSearch() {
      this.requestSession++;
      this.loading = false;
      NProgress.done();
    },
    normalizeSearchPayload(response) {
      if (!response || typeof response !== 'object') return {};
      return (
        response.result || response.data?.result || response.data || response
      );
    },
    async fetchData() {
      if (this.loading || !this.hasMore) return;
      const typeTable = {
        musicVideos: 1004,
        tracks: 1,
        albums: 10,
        artists: 100,
        playlists: 1000,
      };
      const resultKeys = {
        musicVideos: ['mvs', 'mvCount'],
        tracks: ['songs', 'songCount'],
        albums: ['albums', 'albumCount'],
        artists: ['artists', 'artistCount'],
        playlists: ['playlists', 'playlistCount'],
      };
      const type = this.type;
      const session = ++this.requestSession;
      this.loading = true;
      this.failed = false;
      NProgress.start();
      try {
        if (!typeTable[type]) throw new Error('Unknown search category');
        const response = await search({
          keywords: this.keywords,
          type: typeTable[type],
          offset: this.offset,
          limit: 30,
        });
        if (session !== this.requestSession) return;
        const payload = this.normalizeSearchPayload(response);
        const [key, countKey] = resultKeys[type];
        const items = payload[key] || [];
        const ids = new Set(this.result.map(item => item.id));
        this.result.push(
          ...items.filter(item => {
            if (ids.has(item.id)) return false;
            ids.add(item.id);
            return true;
          })
        );
        this.offset += items.length;
        const total = payload[countKey];
        this.hasMore =
          items.length > 0 &&
          payload.hasMore !== false &&
          (typeof total === 'number'
            ? this.offset < total
            : items.length === 30);
      } catch (error) {
        if (session !== this.requestSession) return;
        this.failed = true;
        console.warn('[search] category request failed', error.message);
      } finally {
        if (session === this.requestSession) {
          this.loading = false;
          this.show = true;
          NProgress.done();
        }
      }
    },
  },
};
</script>

<style lang="scss" scoped>
h1 {
  margin-top: 32px;
  margin-bottom: 28px;
  color: var(--color-text);
  span {
    opacity: 0.58;
  }
}
.load-more {
  display: flex;
  justify-content: center;
  margin-top: 32px;
}
.search-status {
  padding: 24px 0;
  color: var(--color-text);
  text-align: center;
  opacity: 0.65;
}

.button.more {
  .svg-icon {
    height: 24px;
    width: 24px;
  }
}
</style>
