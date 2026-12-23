const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const playListUtil = read('src/utils/playList.js');
const homeView = read('src/views/home.vue');
const libraryView = read('src/views/library.vue');
const actions = read('src/store/actions.js');
const requestLayer = read('src/utils/request.js');

assert(
  requestLayer.includes(
    "const DEFAULT_ELECTRON_API_URL = 'http://127.0.0.1:27232/api';"
  ) &&
    requestLayer.includes(
      "const DEFAULT_ELECTRON_API_URL_DEV = 'http://127.0.0.1:10754';"
    ) &&
    requestLayer.includes("const DEFAULT_WEB_API_URL = '/api';") &&
    requestLayer.includes(
      'process.env.VUE_APP_ELECTRON_API_URL || DEFAULT_ELECTRON_API_URL'
    ) &&
    requestLayer.includes(
      'process.env.VUE_APP_ELECTRON_API_URL_DEV || DEFAULT_ELECTRON_API_URL_DEV'
    ),
  'request layer must have runtime API defaults so packaged Electron does not render empty API sections without .env'
);

assert(
  playListUtil.includes("import { isLooseLoggedIn } from '@/utils/auth';"),
  'home recommendations must treat migrated Netease URL login as logged in'
);
assert(
  homeView.includes("import { mapActions, mapState } from 'vuex';") &&
    homeView.includes("...mapActions(['showToast'])") &&
    homeView.includes('markHomeSectionFailed(section, error)') &&
    homeView.includes("this.markHomeSectionFailed('推荐歌单', error)") &&
    homeView.includes("this.markHomeSectionFailed('新专速递', error)") &&
    homeView.includes("this.markHomeSectionFailed('推荐艺人', error)") &&
    homeView.includes("this.markHomeSectionFailed('排行榜', error)"),
  'home sections must fail independently and expose section-level failure reasons'
);
assert(
  !homeView.includes('class="home-refresh-button"') &&
    !homeView.includes('handleAppleMusicRefresh()') &&
    !homeView.includes('handleRecommendPlaylistRefresh()') &&
    !homeView.includes('handleTopListRefresh()') &&
    !homeView.includes('refreshAppleMusic()') &&
    !homeView.includes('home-refresh-spin') &&
    homeView.includes('refreshRecommendPlaylist(showNotice = true)') &&
    homeView.includes('refreshTopList(showNotice = true)') &&
    homeView.includes('refreshRecommendPlaylist(false)') &&
    homeView.includes('refreshTopList(false)') &&
    homeView.includes(':items="appleMusicPlaylists"'),
  'home playlist-style recommendation sections must not expose refresh buttons and must still load silently on activation'
);
assert(
  !libraryView.includes('playlist-refresh-button') &&
    !libraryView.includes('refreshPlaylists()') &&
    !libraryView.includes('refreshingPlaylists') &&
    !libraryView.includes('playlist-refresh-spin'),
  'library playlist refresh button must stay removed after moving refresh controls to the home page'
);
assert(
  homeView.includes('this.show = true;') &&
    homeView.includes('this.recommendPlaylist.items = []') &&
    homeView.includes('this.newReleasesAlbum.items = []') &&
    homeView.includes('this.recommendArtists.items = []') &&
    homeView.includes('this.topList.items = []'),
  'home page must render the shell and keep other sections alive when one section fails'
);
assert(
  playListUtil.includes('try {') &&
    playListUtil.includes('dailyRecommendPlaylist()') &&
    playListUtil.includes('using public recommendations') &&
    playListUtil.includes('Public recommended playlists unavailable') &&
    playListUtil.includes('Recommended playlists unavailable'),
  'home recommendations must fall back to public playlists if daily recommendations fail'
);

for (const pathLiteral of [
  "  '/personalized',",
  "  '/recommend/resource',",
  "  '/album/new',",
  "  '/toplist/artist',",
  "  '/toplist',",
  "  '/top/playlist',",
  "  '/top/playlist/highquality',",
]) {
  assert(
    !requestLayer.includes(pathLiteral),
    `home/explore API ${pathLiteral} must stay on the native YesPlayMusic API`
  );
}

assert(
  libraryView.includes('isLooseLoggedIn') &&
    libraryView.includes("from '@/utils/auth';"),
  'library view must use loose login so migrated login can show library data'
);
assert(
  libraryView.includes('library-unavailable') &&
    libraryView.includes('音乐库暂不可用') &&
    libraryView.includes('会员解析和下载功能可继续使用') &&
    libraryView.includes('hasLibraryProfile()'),
  'library view must show an explicit fallback when only parse/download cookie state is available'
);
assert(
  libraryView.includes('const ensureUserProfile = this.data.user && this.data.user.userId') &&
    libraryView.includes("this.$store.dispatch('fetchUserProfile')") &&
    libraryView.includes('if (!(this.data.user && this.data.user.userId))') &&
    libraryView.indexOf("this.$store.dispatch('fetchUserProfile')") <
      libraryView.indexOf("dispatch('fetchLikedPlaylist')"),
  'library view must restore the migrated login profile before loading user library data'
);
assert(
  libraryView.includes(".dispatch('fetchLikedPlaylist')") &&
    libraryView.includes(
      ".then(() => this.$store.dispatch('fetchLikedSongsWithDetails'))"
    ) &&
    libraryView.includes('if (!(this.data.user && this.data.user.userId))') &&
    libraryView.includes('this.clearLibraryData();') &&
    libraryView.includes('.finally(() => {'),
  'library view must load playlists before liked song details when userId exists and always finish loading'
);

for (const actionName of [
  'fetchLikedSongs',
  'fetchLikedPlaylist',
  'fetchLikedAlbums',
  'fetchLikedArtists',
  'fetchLikedMVs',
  'fetchCloudDisk',
  'fetchPlayHistory',
]) {
  const start = actions.indexOf(`${actionName}:`);
  assert(start >= 0, `missing ${actionName}`);
  const block = actions.slice(
    start,
    actions.indexOf('\n  fetch', start + 1) > -1
      ? actions.indexOf('\n  fetch', start + 1)
      : actions.length
  );
  assert(
    block.includes('isLooseLoggedIn()'),
    `${actionName} must accept migrated Netease URL login state`
  );
}

assert(
  actions.includes(
    "commit('updateLikedXXX', { name: 'songsWithDetails', data: [] });"
  ) &&
    actions.includes('resetLikedSongDetails(commit);') &&
    actions.includes("commit('updateLikedXXX', { name: 'songsWithDetailsFinished', data: true })") &&
    actions.includes("commit('updateLikedXXX', { name: 'songsWithDetailsLoading', data: false })"),
  'liked song detail loading must not leave the library page stuck on failure'
);

console.log('Home, explore, and library data contract check passed.');
