import store from '@/store';
import { desktop } from './desktopBridge';
import { authGetSession } from '@/api/lastfm';

const player = store.state.player;

export function subscribeDesktopControls(self) {
  if (!desktop) return;
  document.body.setAttribute('data-electron-os', desktop.platform);
  const subscriptions = [

    desktop.onChangeRoute(path => {
      self.$router.push(path);
      if (store.state.showLyrics) {
        store.commit('toggleLyrics');
      }
    }),

    desktop.onLastfmToken(async token => {
      try {
        const result = await authGetSession(token);
        const session = result?.data?.session;
        if (!session?.key) throw new Error('Invalid Last.fm session');
        localStorage.setItem('lastfm', JSON.stringify(session));
        store.commit('updateLastfm', session);
        store.dispatch('showToast', '已连接到 Last.fm');
      } catch {
        store.dispatch('showToast', '无法连接到 Last.fm');
      }
    }),

    desktop.onSearch(() => {
      self.$router.push({ name: 'search' });
    }),

    desktop.onPlayPause(playing => {
      if (playing === true) player.play();
      else if (playing === false) {
        if (player.playing) player.pause();
      } else player.playOrPause();
    }),

    desktop.onNext(() => {
      if (player.isPersonalFM) {
        player.playNextFMTrack();
      } else {
        player.playNextTrack();
      }
    }),

    desktop.onPrevious(() => {
      player.playPrevTrack();
    }),

    desktop.onIncreaseVolume(() => {
      if (player.volume + 0.1 >= 1) {
        return (player.volume = 1);
      }
      player.volume += 0.1;
    }),

    desktop.onDecreaseVolume(() => {
      if (player.volume - 0.1 <= 0) {
        return (player.volume = 0);
      }
      player.volume -= 0.1;
    }),

    desktop.onLike(() => {
      store.dispatch('likeATrack', player.currentTrack.id);
    }),

    desktop.onRepeat(() => {
      player.switchRepeatMode();
    }),

    desktop.onShuffle(() => {
      player.switchShuffle();
    }),

    desktop.onRouterGo(where => {
      self.$refs.navbar.go(where);
    }),

    desktop.onNextUp(() => {
      self.$refs.player.goToNextTracksPage();
    }),

    desktop.onRememberCloseOption(value => {
      store.commit('updateSettings', {
        key: 'closeAppOption',
        value,
      });
    }),

    desktop.onSetPosition(position => {
      player.seek(position);
    }),
  ];
  return () => subscriptions.forEach(stop => stop());
}
