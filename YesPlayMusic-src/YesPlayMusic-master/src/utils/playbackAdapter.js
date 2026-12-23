/** Renderer-only contract. The Vuex Player owns the audio and queue. */
export function createPlaybackAdapter(store) {
  const player = () => store.state.player;
  const canEditQueue = () => !player().isPersonalFM;
  function withQueuedTrack(index, expectedId, action) {
    const current = player();
    if (!canEditQueue() || !Number.isInteger(index) || index < 0 ||
        current.playNextList[index] !== expectedId || expectedId == null) return false;
    return action(current);
  }
  function getState() {
    const current = player();
    const track = current.currentTrack || {};
    return {
      trackId: track.id == null ? '' : String(track.id),
      title: track.name || '',
      artist: (track.ar || track.artists || []).map(artist => artist.name).join(', '),
      album: track.al?.name || track.album?.name || '',
      albumId: track.al?.id || track.album?.id || 0,
      artworkUrl: track.al?.picUrl || track.album?.picUrl || '',
      durationMs: Number(track.dt) || 0,
      positionMs: toMilliseconds(current.progress),
      playing: current.playing,
      volume: current.volume,
      repeatMode: current.repeatMode,
      shuffle: current.shuffle,
      canEditQueue: canEditQueue(),
      liked: current.isCurrentTrackLiked,
      generation: current.playbackGeneration,
    };
  }
  function toMilliseconds(seconds) {
    return Number.isFinite(seconds) && seconds >= 0 ? Math.round(seconds * 1000) : 0;
  }
  return {
    getState,
    // Read the audio clock on demand for seek previews; do not create another timer.
    getPosition: () => toMilliseconds(player().seek(null, false)),
    subscribe(listener) {
      return store.watch(getState, listener, { immediate: true });
    },
    togglePlayback: () => player().playOrPause(),
    next: () => player().isPersonalFM ? player().playNextFMTrack() : player().playNextTrack(),
    previous: () => player().playPrevTrack(),
    seek(positionMs) {
      if (!Number.isFinite(positionMs) || positionMs < 0) return false;
      const { durationMs } = getState();
      player().seek((durationMs > 0 ? Math.min(positionMs, durationMs) : positionMs) / 1000);
      return true;
    },
    setVolume(volume) {
      if (!Number.isFinite(volume)) return false;
      player().volume = Math.min(1, Math.max(0, volume));
      return true;
    },
    getQueue() {
      const current = player();
      return {
        next: current.playNextList.slice(),
        list: current.list.slice(),
        currentIndex: current.current,
      };
    },
    like: () => store.dispatch('likeATrack', player().currentTrackID),
    jumpToPlaylistTrack(index, expectedId) {
      const current = player();
      if (!canEditQueue() || !Number.isInteger(index) || index < 0 ||
          current.list[index] !== expectedId || expectedId == null) return false;
      return current.playAtIndex(index);
    },
    jumpToQueuedTrack(index, expectedId) {
      return withQueuedTrack(index, expectedId, current => {
        current.playNextList.splice(index, 1);
        current.playNextList.unshift(expectedId);
        return current.playNextTrack();
      });
    },
    moveQueuedTrack(index, to, expectedId) {
      return withQueuedTrack(index, expectedId, current => {
        if (!Number.isInteger(to) || to < 0 || to >= current.playNextList.length) return false;
        current.playNextList.splice(index, 1);
        current.playNextList.splice(to, 0, expectedId);
        return true;
      });
    },
    removeQueuedTrack(index, expectedId) {
      return withQueuedTrack(index, expectedId, current => {
        current.removeTrackFromQueue(index);
        return true;
      });
    },
    toggleRepeat: () => player().switchRepeatMode(),
    toggleShuffle: () => player().switchShuffle(),
  };
}
