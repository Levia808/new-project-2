// import store, { state, dispatch, commit } from "@/store";
import { isAccountLoggedIn, isLooseLoggedIn } from '@/utils/auth';
import { likeATrack } from '@/api/track';
import { getPlaylistDetail } from '@/api/playlist';
import { getTrackDetail } from '@/api/track';
import {
  userPlaylist,
  userPlayHistory,
  userLikedSongsIDs,
  likedAlbums,
  likedArtists,
  likedMVs,
  cloudDisk,
  userAccount,
} from '@/api/user';

const INITIAL_LIKED_SONG_DETAILS = 64;
const LIKED_SONG_DETAIL_REQUEST_CHUNK_SIZE = 100;
const LIKED_SONG_DETAIL_BATCH_SIZE = 64;

function extractPlaylistTrackIds(result) {
  return (result.playlist?.trackIds || [])
    .map(track => track && track.id)
    .filter(Boolean);
}

function fetchTrackDetailsByIds(trackIds) {
  if (trackIds.length === 0) return Promise.resolve([]);
  const batches = [];
  for (
    let index = 0;
    index < trackIds.length;
    index += LIKED_SONG_DETAIL_REQUEST_CHUNK_SIZE
  ) {
    batches.push(
      trackIds.slice(index, index + LIKED_SONG_DETAIL_REQUEST_CHUNK_SIZE)
    );
  }
  return Promise.all(batches.map(batch => getTrackDetail(batch.join(',')))).then(
    results =>
      results.reduce((songs, result) => songs.concat(result.songs || []), [])
  );
}

function resetLikedSongDetails(commit) {
  commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });
  commit('updateLikedXXX', { name: 'songDetailTrackIds', data: [] });
  commit('updateLikedXXX', { name: 'songsWithDetailsLoadedCount', data: 0 });
  commit('updateLikedXXX', { name: 'songsWithDetailsLoading', data: false });
  commit('updateLikedXXX', { name: 'songsWithDetailsFinished', data: true });
}

export default {
  showToast({ state, commit }, text) {
    if (state.toast.timer !== null) {
      clearTimeout(state.toast.timer);
      commit('updateToast', { show: false, text: '', timer: null });
    }
    commit('updateToast', {
      show: true,
      text,
      timer: setTimeout(() => {
        commit('updateToast', {
          show: false,
          text: state.toast.text,
          timer: null,
        });
      }, 3200),
    });
  },
  likeATrack({ state, commit, dispatch }, id) {
    if (!isAccountLoggedIn()) {
      dispatch('showToast', '此操作需要登录网易云账号');
      return;
    }
    let like = true;
    if (state.liked.songs.includes(id)) like = false;
    likeATrack({ id, like })
      .then(() => {
        if (like === false) {
          commit('updateLikedXXX', {
            name: 'songs',
            data: state.liked.songs.filter(d => d !== id),
          });
        } else {
          let newLikeSongs = state.liked.songs;
          newLikeSongs.push(id);
          commit('updateLikedXXX', {
            name: 'songs',
            data: newLikeSongs,
          });
        }
        dispatch('fetchLikedSongsWithDetails');
      })
      .catch(() => {
        dispatch('showToast', '操作失败，专辑下架或版权锁定');
      });
  },
  fetchLikedSongs: ({ state, commit }) => {
    if (!isLooseLoggedIn() || !state.data.user?.userId) return;
    return userLikedSongsIDs({ uid: state.data.user.userId })
      .then(result => {
        const ids = result.ids || result.data?.ids || result.data || [];
        if (Array.isArray(ids)) {
          commit('updateLikedXXX', {
            name: 'songs',
            data: ids,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'songs', data: [] });
      });
  },
  fetchLikedSongsWithDetails: ({ state, commit }) => {
    if (!state.data.likedSongPlaylistID) {
      resetLikedSongDetails(commit);
      return Promise.resolve();
    }
    commit('updateLikedXXX', { name: 'songsWithDetailsLoading', data: true });
    commit('updateLikedXXX', { name: 'songsWithDetailsFinished', data: false });
    return getPlaylistDetail(state.data.likedSongPlaylistID, true)
      .then(result => {
        const trackIds = extractPlaylistTrackIds(result);
        if (trackIds.length === 0) {
          resetLikedSongDetails(commit);
          return Promise.resolve();
        }
        const initialTrackIds = trackIds.slice(0, INITIAL_LIKED_SONG_DETAILS);
        return fetchTrackDetailsByIds(initialTrackIds).then(songs => {
          commit('updateLikedXXX', {
            name: 'songsWithDetails',
            data: songs,
          });
          commit('updateLikedXXX', { name: 'songDetailTrackIds', data: trackIds });
          commit('updateLikedXXX', {
            name: 'songsWithDetailsLoadedCount',
            data: initialTrackIds.length,
          });
          commit('updateLikedXXX', {
            name: 'songsWithDetailsFinished',
            data: initialTrackIds.length >= trackIds.length,
          });
        });
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });
        commit('updateLikedXXX', { name: 'songDetailTrackIds', data: [] });
        commit('updateLikedXXX', { name: 'songsWithDetailsLoadedCount', data: 0 });
        commit('updateLikedXXX', { name: 'songsWithDetailsFinished', data: true });
      })
      .finally(() => {
        commit('updateLikedXXX', { name: 'songsWithDetailsLoading', data: false });
      });
  },
  fetchMoreLikedSongsWithDetails: ({ state, commit }) => {
    if (
      !state.data.likedSongPlaylistID ||
      state.liked.songsWithDetailsLoading ||
      state.liked.songsWithDetailsFinished
    ) {
      return Promise.resolve();
    }

    commit('updateLikedXXX', { name: 'songsWithDetailsLoading', data: true });

    const ensureTrackIds =
      state.liked.songDetailTrackIds && state.liked.songDetailTrackIds.length
        ? Promise.resolve(state.liked.songDetailTrackIds)
        : getPlaylistDetail(state.data.likedSongPlaylistID, true).then(
            result => {
              const trackIds = extractPlaylistTrackIds(result);
              commit('updateLikedXXX', {
                name: 'songDetailTrackIds',
                data: trackIds,
              });
              return trackIds;
            }
          );

    return ensureTrackIds
      .then(trackIds => {
        const loadedCount = state.liked.songsWithDetailsLoadedCount || 0;
        const nextTrackIds = trackIds.slice(
          loadedCount,
          loadedCount + LIKED_SONG_DETAIL_BATCH_SIZE
        );

        if (nextTrackIds.length === 0) {
          commit('updateLikedXXX', {
            name: 'songsWithDetailsFinished',
            data: true,
          });
          return Promise.resolve();
        }

        return fetchTrackDetailsByIds(nextTrackIds).then(songs => {
          commit('updateLikedXXX', {
            name: 'songsWithDetails',
            data: (state.liked.songsWithDetails || []).concat(songs),
          });
          commit('updateLikedXXX', {
            name: 'songsWithDetailsLoadedCount',
            data: loadedCount + nextTrackIds.length,
          });
          commit('updateLikedXXX', {
            name: 'songsWithDetailsFinished',
            data: loadedCount + nextTrackIds.length >= trackIds.length,
          });
        });
      })
      .catch(() => Promise.resolve())
      .finally(() => {
        commit('updateLikedXXX', {
          name: 'songsWithDetailsLoading',
          data: false,
        });
      });
  },
  fetchLikedPlaylist: ({ state, commit }) => {
    if (!isLooseLoggedIn() || !state.data.user?.userId) return;
    return userPlaylist({
      uid: state.data.user.userId,
      limit: 2000,
      timestamp: new Date().getTime(),
    })
      .then(result => {
        // 兼容两种响应结构：
        // - 原生 10754 路径: { playlist: [...] }
        // - Netease URL bridge 路径: { data: { playlists: [...] } }
        const playlist =
          result.playlist ||
          result.data?.playlist ||
          result.playlists ||
          result.data?.playlists ||
          [];
        if (Array.isArray(playlist)) {
          commit('updateLikedXXX', {
            name: 'playlists',
            data: playlist,
          });
          if (playlist[0]?.id) {
            commit('updateData', {
              key: 'likedSongPlaylistID',
              value: playlist[0].id,
            });
          }
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'playlists', data: [] });
      });
  },
  fetchLikedAlbums: ({ commit }) => {
    if (!isLooseLoggedIn()) return;
    return likedAlbums({ limit: 2000 })
      .then(result => {
        const data = result.data?.data || result.data || [];
        if (Array.isArray(data)) {
          commit('updateLikedXXX', {
            name: 'albums',
            data,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'albums', data: [] });
      });
  },
  fetchLikedArtists: ({ commit }) => {
    if (!isLooseLoggedIn()) return;
    return likedArtists({ limit: 2000 })
      .then(result => {
        const data = result.data?.data || result.data || [];
        if (Array.isArray(data)) {
          commit('updateLikedXXX', {
            name: 'artists',
            data,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'artists', data: [] });
      });
  },
  fetchLikedMVs: ({ commit }) => {
    if (!isLooseLoggedIn()) return;
    return likedMVs({ limit: 1000 })
      .then(result => {
        const data = result.data?.data || result.data || [];
        if (Array.isArray(data)) {
          commit('updateLikedXXX', {
            name: 'mvs',
            data,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'mvs', data: [] });
      });
  },
  fetchCloudDisk: ({ commit }) => {
    if (!isLooseLoggedIn()) return;
    return cloudDisk({ limit: 1000 })
      .then(result => {
        const data = result.data?.data || result.data || [];
        if (Array.isArray(data)) {
          commit('updateLikedXXX', {
            name: 'cloudDisk',
            data,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'cloudDisk', data: [] });
      });
  },
  fetchPlayHistory: ({ state, commit }) => {
    if (!isLooseLoggedIn() || !state.data.user?.userId) return;
    return Promise.all([
      userPlayHistory({ uid: state.data.user.userId, type: 0 }),
      userPlayHistory({ uid: state.data.user.userId, type: 1 }),
    ])
      .then(result => {
        const data = {};
        const dataType = { 0: 'allData', 1: 'weekData' };
        if (result[0] && result[1]) {
          for (let i = 0; i < result.length; i++) {
            const rows =
              result[i][dataType[i]] || result[i].data?.[dataType[i]] || [];
            const songData = rows.map(item => {
              const song = item.song;
              song.playCount = item.playCount;
              return song;
            });
            data[[dataType[i]]] = songData;
          }
          commit('updateLikedXXX', {
            name: 'playHistory',
            data: data,
          });
        }
      })
      .catch(() => {
        commit('updateLikedXXX', {
          name: 'playHistory',
          data: { weekData: [], allData: [] },
        });
      });
  },
  fetchUserProfile: ({ commit }) => {
    if (!isLooseLoggedIn()) return;
    return userAccount().then(result => {
      const profile =
        result.profile || result.data?.profile || result.data?.account;
      if (profile) {
        commit('updateData', { key: 'user', value: profile });
      }
    });
  },
};
