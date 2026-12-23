<template>
  <div class="cover-row" :style="rowStyles">
    <div
      v-for="item in items"
      :key="item.id"
      class="item"
      :class="{
        artist: type === 'artist',
        'playlist-card': type === 'playlist',
        'playlist-card--flip':
          type === 'playlist' && playlistCardHoverMode === 'flip',
        'playlist-card--overlay':
          type === 'playlist' && playlistCardHoverMode === 'overlay',
      }"
      :style="getItemStyles(item)"
      @click="handleItemClick(item)"
    >
      <Cover
        :id="item.id"
        :image-url="getImageUrl(item)"
        :type="type"
        :cover-hover="type !== 'playlist'"
        :always-show-play-button="type !== 'playlist'"
        :disable-navigation="type === 'playlist'"
        :play-button-size="type === 'artist' ? 26 : playButtonSize"
      />
      <div
        class="text"
        :class="{ 'playlist-card__content': type === 'playlist' }"
      >
        <div v-if="showPlayCount" class="info">
          <span class="play-count"
            ><svg-icon icon-class="play" />{{
              item.playCount | formatPlayCount
            }}
          </span>
        </div>
        <div class="title" :style="{ fontSize: subTextFontSize }">
          <span v-if="isExplicit(item)" class="explicit-symbol"
            ><ExplicitSymbol
          /></span>
          <span v-if="isPrivacy(item)" class="lock-icon">
            <svg-icon icon-class="lock"
          /></span>
          <router-link :to="getTitleLink(item)">{{ item.name }}</router-link>
        </div>
        <div v-if="type !== 'artist' && subText !== 'none'" class="info">
          <span v-html="getSubText(item)"></span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import Cover from '@/components/Cover.vue';
import ExplicitSymbol from '@/components/ExplicitSymbol.vue';
import { getArtistImageUrl, resizeImageUrl } from '@/utils/image';
import { mapState } from 'vuex';

export default {
  name: 'CoverRow',
  components: {
    Cover,
    ExplicitSymbol,
  },
  props: {
    items: { type: Array, required: true },
    type: { type: String, required: true },
    subText: { type: String, default: 'none' },
    subTextFontSize: { type: String, default: '16px' },
    showPlayCount: { type: Boolean, default: false },
    columnNumber: { type: Number, default: 5 },
    gap: { type: String, default: '44px 24px' },
    playButtonSize: { type: Number, default: 22 },
    imageSize: { type: Number, default: 512 },
  },
  computed: {
    ...mapState(['settings']),
    rowStyles() {
      return {
        'grid-template-columns': `repeat(${this.columnNumber}, 1fr)`,
        gap: this.gap,
      };
    },
    playlistCardHoverMode() {
      const value = this.settings?.playlistCardHoverMode || 'flip';
      return ['flip', 'overlay'].includes(value) ? value : 'flip';
    },
  },
  methods: {
    getSubText(item) {
      if (this.subText === 'copywriter') return item.copywriter;
      if (this.subText === 'description') return item.description;
      if (this.subText === 'updateFrequency') return item.updateFrequency;
      if (this.subText === 'creator') return 'by ' + item.creator.nickname;
      if (this.subText === 'releaseYear')
        return new Date(item.publishTime).getFullYear();
      if (this.subText === 'artist') {
        if (item.artist !== undefined)
          return `<a href="/artist/${item.artist.id}">${item.artist.name}</a>`;
        if (item.artists !== undefined)
          return `<a href="/artist/${item.artists[0].id}">${item.artists[0].name}</a>`;
      }
      if (this.subText === 'albumType+releaseYear') {
        let albumType = item.type;
        if (item.type === 'EP/Single') {
          albumType = item.size === 1 ? 'Single' : 'EP';
        } else if (item.type === 'Single') {
          albumType = 'Single';
        } else if (item.type === '专辑') {
          albumType = 'Album';
        }
        return `${albumType} · ${new Date(item.publishTime).getFullYear()}`;
      }
      if (this.subText === 'appleMusic') return 'by Apple Music';
    },
    isPrivacy(item) {
      return this.type === 'playlist' && item.privacy === 10;
    },
    isExplicit(item) {
      return this.type === 'album' && (item.mark & 1048576) === 1048576;
    },
    getTitleLink(item) {
      return `/${this.type}/${item.id}`;
    },
    getItemStyles(item) {
      if (this.type !== 'playlist') return {};
      return {
        '--playlist-card-cover': `url("${this.getImageUrl(item)}")`,
      };
    },
    getImageUrl(item) {
      if (this.type === 'artist') return getArtistImageUrl(item, 512);
      return resizeImageUrl(
        item.picUrl || item.coverImgUrl || item.img1v1Url,
        this.type === 'playlist'
          ? Math.max(this.imageSize, 1024)
          : this.imageSize
      );
    },
    handleItemClick(item) {
      if (this.type !== 'playlist') return;
      this.$router.push({ name: this.type, params: { id: item.id } });
    },
  },
};
</script>

<style lang="scss" scoped>
.cover-row {
  display: grid;
}

.item {
  color: var(--color-text);
  .text {
    margin-top: 10px;
    .title {
      font-size: 15px;
      font-weight: 620;
      line-height: 1.35;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 2;
      overflow: hidden;
      word-break: break-all;
    }
    .info {
      margin-top: 3px;
      font-size: 12px;
      color: var(--color-secondary);
      line-height: 1.4;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 2;
      overflow: hidden;
      word-break: break-word;
    }
  }
}

.item.artist {
  display: flex;
  flex-direction: column;
  text-align: center;
  .cover {
    display: flex;
  }
  .title {
    margin-top: 4px;
  }
}

.item.playlist-card {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  position: relative;
  cursor: pointer;
  transition: transform 0.28s ease, opacity 0.28s ease;

  &:hover {
    transform: translateY(-4px);
  }

  .cover {
    transition: transform 0.28s ease, opacity 0.28s ease;
  }

  ::v-deep .cover-container,
  ::v-deep .progressive-image,
  ::v-deep .shadow {
    aspect-ratio: 1 / 1;
    border-radius: 10px;
  }

  ::v-deep .progressive-image {
    border: 0;
  }

  ::v-deep .shade {
    height: 100%;
  }

  .playlist-card__content {
    box-sizing: border-box;
    position: static;
    inset: auto;
    z-index: auto;
    margin-top: 12px;
    padding: 0 2px;
    background: transparent;
    transition: none;
  }

  .playlist-card__content .title {
    margin: 0;
    font-size: 16px;
    line-height: 20px;
    font-weight: 600;
    color: var(--color-text);
    -webkit-line-clamp: 2;
  }

  .playlist-card__content .info {
    margin-top: 4px;
    font-size: 12px;
    line-height: 18px;
    color: var(--color-secondary);
    opacity: 0.72;
    -webkit-line-clamp: 2;
  }
}

.item.playlist-card--flip {
  &:hover .cover {
    transform: scale(1.03);
  }
}

.item.playlist-card--overlay {
  .cover {
    transform: scale(1);
    opacity: 1;
  }

  &:hover .cover {
    transform: scale(1.05);
    opacity: 1;
  }

  .playlist-card__content {
    transform: none;
  }
}

@media (max-width: 834px) {
  .item .text .title {
    font-size: 14px;
  }

  .item.playlist-card .playlist-card__content {
    margin-top: 10px;

    .title {
      font-size: 14px;
    }

    .info {
      font-size: 12px;
      -webkit-line-clamp: 2;
    }
  }
}

.explicit-symbol {
  opacity: 0.28;
  color: var(--color-text);
  float: right;
  .svg-icon {
    margin-bottom: -3px;
  }
}

.lock-icon {
  opacity: 0.28;
  color: var(--color-text);
  margin-right: 4px;
  // float: right;
  .svg-icon {
    height: 12px;
    width: 12px;
  }
}

.play-count {
  font-weight: 600;
  opacity: 0.58;
  color: var(--color-text);
  font-size: 12px;
  .svg-icon {
    margin-right: 3px;
    height: 8px;
    width: 8px;
  }
}
</style>
