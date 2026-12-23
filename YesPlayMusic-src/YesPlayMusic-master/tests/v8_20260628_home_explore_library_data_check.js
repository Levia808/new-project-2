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
  libraryView.includes('library-unavailable') &&
    libraryView.includes('音乐库暂不可用') &&
    libraryView.includes('会员解析和下载功能仍可继续使用') &&
    libraryView.includes('hasLibraryProfile()'),
  'library view must show an explicit fallback when only parse/download cookie state is available'
);

// Exercise the actual view methods: entitlement-only state is not a library identity.
const babel = require('@babel/core');
const compiler = require('vue-template-compiler');
const script = compiler.parseComponent(libraryView).script.content;
const ast = babel.parseSync(script, { configFile: false, babelrc: false });
const component = ast.program.body.find(node => node.type === 'ExportDefaultDeclaration').declaration;
const methods = component.properties.find(node => node.key.name === 'methods').value.properties;
const readViewMethod = name => {
  const node = methods.find(prop => prop.key?.name === name);
  return require('node:vm').runInNewContext(`({${script.slice(node.start, node.end)}}).${name}`);
};

async function checkLibraryReadContract() {
  async function load(user, restoredUser, failPlaylists = false) {
    const calls = [];
    const view = {
      data: { user },
      loadData: readViewMethod('loadData'),
      loadLibraryBackgroundData: readViewMethod('loadLibraryBackgroundData'),
      restoreNeteaseUrlProfile: async () => {
        calls.push('restore');
        if (restoredUser) view.data.user = restoredUser;
      },
      $store: { async dispatch(action) {
        calls.push(action);
        if (failPlaylists && action === 'fetchLikedPlaylist') throw new Error('fixture failure');
      } },
      finishInitialLibraryLoad: () => calls.push('finished'),
      showToast: () => calls.push('error'),
    };
    const pending = view.loadData();
    assert(pending === view.loadData(), 'library must coalesce concurrent loads');
    await pending;
    assert(view.libraryDataPromise === null && calls.at(-1) === 'finished', 'all paths must leave loading');
    return { calls, view };
  }
  const restored = await load({}, { userId: 123 });
  const { calls } = restored;
  assert(calls[0] === 'restore' && calls[1] === 'fetchUserProfile' &&
    calls.indexOf('fetchLikedPlaylist') > 1 && calls.indexOf('fetchLikedSongsWithDetails') > calls.indexOf('fetchLikedPlaylist') &&
    restored.view.libraryDataLoaded, 'migrated account must restore its profile before loading playlist and details');
  const absent = await load({}, null);
  assert(!absent.calls.includes('fetchLikedPlaylist') && !absent.view.libraryDataLoaded,
    'authorization for parsing or downloads alone must not load a library; a later login can retry');
  const failed = await load({ userId: 123 }, null, true);
  assert(failed.calls.includes('error') && !failed.calls.includes('fetchLikedSongsWithDetails') && !failed.view.libraryDataLoaded,
    'playlist failure must report an error, never fetch details and leave the view retryable');
}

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

checkLibraryReadContract().then(() => {
  console.log('Home, explore, and library data contract check passed.');
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
