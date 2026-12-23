<template>
  <div v-show="show" class="home">
    <div
      v-if="settings.showPlaylistsByAppleMusic !== false"
      class="index-row first-row"
    >
      <div class="title"> by Apple Music </div>
      <CoverRow
        :type="'playlist'"
        :items="appleMusicPlaylists"
        sub-text="appleMusic"
        :image-size="1024"
      />
    </div>
    <div class="index-row">
      <div class="title">
        {{ $t('home.recommendPlaylist') }}
        <router-link to="/explore?category=推荐歌单">{{
          $t('home.seeMore')
        }}</router-link>
      </div>
      <CoverRow
        :type="'playlist'"
        :items="recommendPlaylist.items"
        sub-text="copywriter"
      />
    </div>
    <div class="index-row">
      <div class="title"> For You </div>
      <div class="for-you-row">
        <DailyTracksCard ref="DailyTracksCard" />
        <FMCard />
      </div>
    </div>
    <div class="index-row">
      <div class="title">{{ $t('home.recommendArtist') }}</div>
      <CoverRow
        type="artist"
        :column-number="6"
        :items="recommendArtists.items"
      />
    </div>
    <div class="index-row">
      <div class="title">
        {{ $t('home.newAlbum') }}
        <router-link to="/new-album">{{ $t('home.seeMore') }}</router-link>
      </div>
      <CoverRow
        type="album"
        :items="newReleasesAlbum.items"
        sub-text="artist"
      />
    </div>
    <div class="index-row">
      <div class="title">
        {{ $t('home.charts') }}
        <router-link to="/explore?category=排行榜">{{
          $t('home.seeMore')
        }}</router-link>
      </div>
      <CoverRow
        type="playlist"
        :items="topList.items"
        sub-text="updateFrequency"
        :image-size="1024"
      />
    </div>
  </div>
</template>

<script>
import { toplists } from '@/api/playlist';
import { toplistOfArtists } from '@/api/artist';
import { newAlbums } from '@/api/album';
import { byAppleMusic } from '@/utils/staticData';
import { getRecommendPlayList } from '@/utils/playList';
import NProgress from 'nprogress';
import { mapActions, mapState } from 'vuex';
import CoverRow from '@/components/CoverRow.vue';
import FMCard from '@/components/FMCard.vue';
import DailyTracksCard from '@/components/DailyTracksCard.vue';

export default {
  name: 'Home',
  components: { CoverRow, FMCard, DailyTracksCard },
  data() {
    return {
      show: false,
      appleMusicPlaylists: [],
      recommendPlaylist: { items: [] },
      newReleasesAlbum: { items: [] },
      topList: {
        items: [],
        ids: [19723756, 180106, 60198, 3812895, 60131],
      },
      recommendArtists: {
        items: [],
        indexs: [],
      },
    };
  },
  computed: {
    ...mapState(['settings']),
  },
  activated() {
    this.loadData();
    this.$parent.$refs.scrollbar.restorePosition();
  },
  methods: {
    ...mapActions(['showToast']),
    markHomeSectionFailed(section, error) {
      const message = `${section}加载失败：${error?.message || error}`;
      console.warn(message);
      this.showToast(message);
    },
    shufflePlaylists(items) {
      return items
        .map(item => ({ item, order: Math.random() }))
        .sort((a, b) => a.order - b.order)
        .map(({ item }) => item);
    },
    refreshRecommendPlaylist(showNotice = true) {
      return getRecommendPlayList(10, false)
        .then(items => {
          this.recommendPlaylist.items = items;
          if (showNotice) this.showToast('推荐歌单已刷新');
        })
        .catch(error => {
          this.recommendPlaylist.items = [];
          this.markHomeSectionFailed('推荐歌单', error);
        });
    },
    refreshTopList(showNotice = true) {
      return toplists()
        .then(data => {
          this.topList.items = (data.list || []).filter(l =>
            this.topList.ids.includes(l.id)
          );
          if (showNotice) this.showToast('排行榜已刷新');
        })
        .catch(error => {
          this.topList.items = [];
          this.markHomeSectionFailed('排行榜', error);
        });
    },
    loadData() {
      setTimeout(() => {
        if (!this.show) NProgress.start();
      }, 1000);
      this.show = true;
      NProgress.done();
      if (this.appleMusicPlaylists.length === 0) {
        this.appleMusicPlaylists = this.shufflePlaylists(byAppleMusic);
      }
      this.refreshRecommendPlaylist(false);
      newAlbums({
        area: this.settings.musicLanguage ?? 'ALL',
        limit: 10,
      })
        .then(data => {
          this.newReleasesAlbum.items = data.albums || [];
        })
        .catch(error => {
          this.newReleasesAlbum.items = [];
          this.markHomeSectionFailed('新专速递', error);
        });

      const toplistOfArtistsAreaTable = {
        all: null,
        zh: 1,
        ea: 2,
        jp: 4,
        kr: 3,
      };
      toplistOfArtists(
        toplistOfArtistsAreaTable[this.settings.musicLanguage ?? 'all']
      )
        .then(data => {
          const artists = data.list?.artists || [];
          let indexs = [];
          while (indexs.length < Math.min(6, artists.length)) {
            let tmp = ~~(Math.random() * artists.length);
            if (!indexs.includes(tmp)) indexs.push(tmp);
          }
          this.recommendArtists.indexs = indexs;
          this.recommendArtists.items = artists.filter((l, index) =>
            indexs.includes(index)
          );
        })
        .catch(error => {
          this.recommendArtists.indexs = [];
          this.recommendArtists.items = [];
          this.markHomeSectionFailed('推荐艺人', error);
        });
      this.refreshTopList(false);
      this.$refs.DailyTracksCard.loadDailyTracks?.();
    },
  },
};
</script>

<style lang="scss" scoped>
.index-row {
  margin-top: 44px;
}
.index-row.first-row {
  margin-top: 20px;
}
.playlists {
  display: flex;
  flex-wrap: wrap;
  margin: 0 -12px;
  .index-playlist {
    margin: 12px 12px 24px 12px;
  }
}

.title {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 18px;
  font-size: 22px;
  font-weight: 720;
  letter-spacing: -0.02em;
  color: var(--color-text);

  a {
    font-size: 13px;
    font-weight: 600;
    color: var(--color-secondary);
    transition: color var(--motion-dur-hover, 130ms) ease;
    &:hover {
      color: var(--color-primary);
      text-decoration: none;
    }
  }
}

footer {
  display: flex;
  justify-content: center;
  margin-top: 48px;
}

.for-you-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
  margin-bottom: 56px;
}
</style>
