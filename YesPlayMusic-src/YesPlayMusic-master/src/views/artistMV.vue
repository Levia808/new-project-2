<template>
  <div v-show="show">
    <h1>
      <ProgressiveImage
        class="avatar"
        :src="artistImageUrl"
        :image-style="avatarImageStyle"
        loader-variant="circle-1"
      />{{ artist.name }}'s Music Videos
    </h1>
    <MvRow :mvs="mvs" subtitle="publishTime" />
    <div class="load-more">
      <ButtonTwoTone v-show="hasMore" color="grey" @click.native="loadMVs">{{
        $t('explore.loadMore')
      }}</ButtonTwoTone>
    </div>
  </div>
</template>

<script>
import { artistMv, getArtist } from '@/api/artist';
import NProgress from 'nprogress';

import ButtonTwoTone from '@/components/ButtonTwoTone.vue';
import MvRow from '@/components/MvRow.vue';
import ProgressiveImage from '@/components/ProgressiveImage.vue';
import { getArtistImageUrl } from '@/utils/image';

export default {
  name: 'ArtistMV',
  components: {
    MvRow,
    ButtonTwoTone,
    ProgressiveImage,
  },
  beforeRouteUpdate(to, from, next) {
    this.id = to.params.id;
    this.loadData();
    next();
  },
  data() {
    return {
      id: 0,
      show: false,
      hasMore: true,
      artist: {},
      mvs: [],
    };
  },
  computed: {
    artistImageUrl() {
      return getArtistImageUrl(this.artist, 1024);
    },
    avatarImageStyle() {
      return {
        width: '44px',
        height: '44px',
        borderRadius: '50%',
      };
    },
  },
  created() {
    this.id = this.$route.params.id;
    this.loadData();
  },
  activated() {
    if (this.$route.params.id !== this.id) {
      this.id = this.$route.params.id;
      this.mvs = [];
      this.artist = {};
      this.show = false;
      this.hasMore = true;
      this.loadData();
    }
  },
  methods: {
    loadData() {
      setTimeout(() => {
        if (!this.show) NProgress.start();
      }, 1000);
      getArtist(this.id).then(data => {
        this.artist = data.artist;
      });
      this.loadMVs();
    },
    loadMVs() {
      artistMv({ id: this.id, limit: 100, offset: this.mvs.length }).then(
        data => {
          this.mvs.push(...data.mvs);
          this.hasMore = data.hasMore;
          NProgress.done();
          this.show = true;
        }
      );
    },
  },
};
</script>

<style lang="scss" scoped>
h1 {
  font-size: 42px;
  color: var(--color-text);
  .avatar {
    display: inline-block;
    height: 44px;
    width: 44px;
    margin-right: 12px;
    vertical-align: -7px;
    border-radius: 50%;
  }
}
.load-more {
  display: flex;
  justify-content: center;
}
</style>
