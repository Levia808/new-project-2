<template>
  <div
    class="cover"
    :class="{ 'cover-hover': coverHover }"
    @mouseover="focus = true"
    @mouseleave="focus = false"
    @click="handleClick"
  >
    <div class="cover-container">
      <div class="shade">
        <button
          v-show="focus && alwaysShowPlayButton"
          class="play-button"
          :style="playButtonStyles"
          @click.stop="play()"
          ><svg-icon icon-class="play" />
        </button>
      </div>
      <ProgressiveImage
        :src="imageUrl"
        :image-style="imageStyles"
        :loader-variant="imageLoaderVariant"
      />
      <transition v-if="coverHover || alwaysShowShadow" name="fade">
        <div
          v-show="focus || alwaysShowShadow"
          class="shadow"
          :style="shadowStyles"
        ></div>
      </transition>
    </div>
  </div>
</template>

<script>
import ProgressiveImage from '@/components/ProgressiveImage.vue';

export default {
  components: { ProgressiveImage },
  props: {
    id: { type: Number, required: true },
    type: { type: String, required: true },
    imageUrl: { type: String, required: true },
    fixedSize: { type: Number, default: 0 },
    playButtonSize: { type: Number, default: 22 },
    coverHover: { type: Boolean, default: true },
    alwaysShowPlayButton: { type: Boolean, default: true },
    alwaysShowShadow: { type: Boolean, default: false },
    clickCoverToPlay: { type: Boolean, default: false },
    disableNavigation: { type: Boolean, default: false },
    shadowMargin: { type: Number, default: 12 },
    radius: { type: Number, default: 12 },
  },
  data() {
    return {
      focus: false,
    };
  },
  computed: {
    imageStyles() {
      let styles = {};
      if (this.fixedSize !== 0) {
        styles.width = this.fixedSize + 'px';
        styles.height = this.fixedSize + 'px';
      } else {
        styles.width = '100%';
      }
      if (this.type === 'artist') styles.borderRadius = '50%';
      return styles;
    },
    playButtonStyles() {
      let styles = {};
      styles.width = this.playButtonSize + '%';
      styles.height = this.playButtonSize + '%';
      return styles;
    },
    shadowStyles() {
      let styles = {};
      styles.backgroundImage = `url(${this.imageUrl})`;
      if (this.type === 'artist') styles.borderRadius = '50%';
      return styles;
    },
    imageLoaderVariant() {
      return this.type === 'artist' ? 'circle-1' : 'mosaic';
    },
  },
  methods: {
    handleClick() {
      if (this.disableNavigation) return;
      this.clickCoverToPlay ? this.play() : this.goTo();
    },
    play() {
      const player = this.$store.state.player;
      const playActions = {
        album: player.playAlbumByID,
        playlist: player.playPlaylistByID,
        artist: player.playArtistByID,
      };
      playActions[this.type].bind(player)(this.id);
    },
    goTo() {
      this.$router.push({ name: this.type, params: { id: this.id } });
    },
  },
};
</script>

<style lang="scss" scoped>
.cover {
  position: relative;
  transition: transform var(--motion-dur-hover, 130ms) var(--motion-ease-enter);
}
.cover-container {
  position: relative;
  width: 100%;
  border-radius: var(--radius-md, 12px);
}
.progressive-image {
  border-radius: var(--radius-md, 12px);
  width: 100%;
  user-select: none;
  aspect-ratio: 1 / 1;
  border: 1px solid var(--color-border-hairline);
  box-shadow: var(--shadow-xs);
  transition: box-shadow var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
}

.cover-hover {
  &:hover {
    cursor: pointer;
    transform: translateY(-2px);
  }
  &:hover .progressive-image {
    box-shadow: var(--shadow-md);
  }
}

.shade {
  position: absolute;
  z-index: 3;
  top: 0;
  height: calc(100% - 3px);
  width: 100%;
  background: transparent;
  display: flex;
  justify-content: center;
  align-items: center;
}
.play-button {
  display: flex;
  justify-content: center;
  align-items: center;
  color: #252630;
  backdrop-filter: blur(10px);
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(255, 255, 255, 0.45);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.22);
  height: 22%;
  width: 22%;
  border-radius: 50%;
  cursor: default;
  transition: transform var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease;
  .svg-icon {
    width: 46%;
    margin-left: 3px;
  }
  &:hover {
    background: var(--color-primary);
    border-color: var(--color-primary);
    color: #ffffff;
    transform: scale(1.06);
  }
  &:active {
    transform: scale(0.94);
  }
}

.shadow {
  position: absolute;
  top: 10px;
  height: 100%;
  width: 100%;
  filter: blur(18px) opacity(0.32);
  transform: scale(0.92, 0.95);
  z-index: -1;
  background-size: cover;
  border-radius: var(--radius-md, 12px);
  aspect-ratio: 1 / 1;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--motion-dur-icon, 160ms) var(--motion-ease-enter);
}
.fade-enter,
.fade-leave-to {
  opacity: 0;
}
</style>
