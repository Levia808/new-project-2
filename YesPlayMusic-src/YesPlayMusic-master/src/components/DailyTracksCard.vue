<template>
  <div class="daily-recommend-card" @click="goToDailyTracks">
    <img
      :key="coverUrl"
      :src="coverUrl"
      loading="lazy"
      @load="useAnimation = true"
      @error="useAnimation = false"
      :class="{ moving: useAnimation }"
    />
    <div class="container">
      <div class="title-box">
        <div class="title">
          <span>每</span>
          <span>日</span>
          <span>推</span>
          <span>荐</span>
        </div>
      </div>
    </div>
    <button class="play-button" @click.stop="playDailyTracks">
      <svg-icon icon-class="play" />
    </button>
  </div>
</template>

<script>
import locale from '@/locale';
import { mapMutations, mapState, mapActions } from 'vuex';
import { dailyRecommendTracks } from '@/api/playlist';
import { isAccountLoggedIn } from '@/utils/auth';
import sample from 'lodash/sample';

const defaultCovers = [
  'https://p2.music.126.net/0-Ybpa8FrDfRgKYCTJD8Xg==/109951164796696795.jpg',
  'https://p2.music.126.net/QxJA2mr4hhb9DZyucIOIQw==/109951165422200291.jpg',
  'https://p1.music.126.net/AhYP9TET8l-VSGOpWAKZXw==/109951165134386387.jpg',
];

export default {
  name: 'DailyTracksCard',
  data() {
    return { useAnimation: false };
  },
  computed: {
    ...mapState(['dailyTracks']),
    coverUrl() {
      return `${
        this.dailyTracks[0]?.al.picUrl || sample(defaultCovers)
      }?param=1024y1024`;
    },
  },
  watch: {
    coverUrl() {
      this.useAnimation = false;
    },
  },
  created() {
    if (this.dailyTracks.length === 0) this.loadDailyTracks();
  },
  methods: {
    ...mapActions(['showToast']),
    ...mapMutations(['updateDailyTracks']),
    loadDailyTracks() {
      if (!isAccountLoggedIn()) return;
      dailyRecommendTracks()
        .then(result => {
          this.updateDailyTracks(result.data.dailySongs);
        })
        .catch(() => {});
    },
    goToDailyTracks() {
      this.$router.push({ name: 'dailySongs' });
    },
    playDailyTracks() {
      if (!isAccountLoggedIn()) {
        this.showToast(locale.t('toast.needToLogin'));
        return;
      }
      let trackIDs = this.dailyTracks.map(t => t.id);
      this.$store.state.player.replacePlaylist(
        trackIDs,
        '/daily/songs',
        'url',
        this.dailyTracks[0].id
      );
    },
  },
};
</script>

<style lang="scss" scoped>
.daily-recommend-card {
  border-radius: var(--radius-lg, 16px);
  border: 1px solid var(--color-border-hairline);
  box-shadow: var(--shadow-sm);
  height: 198px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  z-index: 1;
  transition: transform var(--motion-dur-layout, 360ms) var(--motion-ease-enter),
    box-shadow var(--motion-dur-layout, 360ms) var(--motion-ease-enter);
  &:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-md);
  }
}

img {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  z-index: -1;
}

img.moving {
  animation: move 38s infinite;
  animation-direction: alternate;
}

.container {
  background: linear-gradient(
    to left,
    rgba(20, 19, 26, 0.08),
    rgba(20, 19, 26, 0.44)
  );
  height: 198px;
  width: 55%;
  display: flex;
  align-items: center;
  border-radius: var(--radius-lg, 16px);
}

.title-box {
  height: 148px;
  width: 148px;
  color: #ffffff;
  display: flex;
  justify-content: center;
  align-items: center;
  margin-left: 24px;
  user-select: none;
  .title {
    height: 100%;
    width: 100%;
    font-weight: 700;
    font-size: 58px;
    line-height: 48px;
    opacity: 0.96;
    display: grid;
    grid-template-columns: 1fr 1fr;
    justify-items: center;
    place-items: center;
  }
}

.play-button {
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.35);
  color: #252630;
  position: absolute;
  right: 20px;
  bottom: 20px;
  background: rgba(255, 255, 255, 0.92);
  border-radius: 50%;
  display: flex;
  justify-content: center;
  align-items: center;
  height: 42px;
  width: 42px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.22);
  transition: transform var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease,
    color var(--motion-dur-hover, 130ms) ease;
  cursor: default;

  .svg-icon {
    margin-left: 3px;
    height: 16px;
    width: 16px;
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

@keyframes move {
  0% {
    transform: translateY(0);
  }
  100% {
    transform: translateY(-50%);
  }
}
</style>
