import router from '../router';
import state from '../store/state';
import {
  recommendPlaylist,
  dailyRecommendPlaylist,
  getPlaylistDetail,
} from '@/api/playlist';
import { isLooseLoggedIn } from '@/utils/auth';

export function hasListSource() {
  return !state.player.isPersonalFM && state.player.playlistSource.id !== 0;
}

export function goToListSource() {
  router.push({ path: getListSourcePath() });
}

export function getListSourcePath() {
  if (state.player.playlistSource.id === state.data.likedSongPlaylistID) {
    return '/library/liked-songs';
  } else if (state.player.playlistSource.type === 'url') {
    return state.player.playlistSource.id;
  } else if (state.player.playlistSource.type === 'cloudDisk') {
    return '/library';
  } else {
    return `/${state.player.playlistSource.type}/${state.player.playlistSource.id}`;
  }
}

export async function getRecommendPlayList(limit, removePrivateRecommand) {
  if (isLooseLoggedIn()) {
    let recommend = [];
    try {
      const dailyPlaylists = await dailyRecommendPlaylist();
      recommend = dailyPlaylists.recommend ?? [];
    } catch (error) {
      console.warn(
        `Daily recommended playlists unavailable, using public recommendations: ${
          error?.message || error
        }`
      );
    }
    let publicPlaylists = [];
    try {
      const response = await recommendPlaylist({ limit });
      publicPlaylists = response.result || [];
    } catch (error) {
      console.warn(
        `Public recommended playlists unavailable: ${error?.message || error}`
      );
    }
    if (recommend.length) {
      if (removePrivateRecommand) recommend = recommend.slice(1);
      await replaceRecommendResult(recommend);
    }
    return getUniquePlaylists(recommend.concat(publicPlaylists)).slice(
      0,
      limit
    );
  } else {
    try {
      const response = await recommendPlaylist({ limit });
      return getUniquePlaylists(response.result || []);
    } catch (error) {
      console.warn(
        `Recommended playlists unavailable: ${error?.message || error}`
      );
      return [];
    }
  }
}

function getUniquePlaylists(playlists) {
  const seen = new Set();
  return (playlists || []).filter(playlist => {
    if (!playlist || playlist.id === undefined || playlist.id === null) {
      return false;
    }
    const id = String(playlist.id);
    if (seen.has(id)) return false;
    seen.add(id);
    return true;
  });
}

async function replaceRecommendResult(recommend) {
  for (let r of recommend) {
    if (specialPlaylist.indexOf(r.id) > -1) {
      const data = await getPlaylistDetail(r.id, true);
      const playlist = data.playlist;
      if (playlist) {
        r.name = playlist.name;
        r.picUrl = playlist.coverImgUrl;
      }
    }
  }
}

const specialPlaylist = [3136952023, 2829883282, 2829816518, 2829896389];
