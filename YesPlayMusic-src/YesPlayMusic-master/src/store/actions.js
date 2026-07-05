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
      commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });
      return Promise.resolve();
    }
    return getPlaylistDetail(state.data.likedSongPlaylistID, true)
      .then(result => {
        if (!result.playlist?.trackIds?.length) {
          commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });
          return Promise.resolve();
        }
        return getTrackDetail(
          result.playlist.trackIds
            .slice(0, 12)
            .map(t => t.id)
            .join(',')
        ).then(result => {
          commit('updateLikedXXX', {
            name: 'songsWithDetails',
            data: result.songs,
          });
        });
      })
      .catch(() => {
        commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });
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
        const playlist = result.playlist || result.data?.playlist || [];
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
