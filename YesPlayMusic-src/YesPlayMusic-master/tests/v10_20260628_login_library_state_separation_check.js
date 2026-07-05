const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const loginAccount = read('src/views/loginAccount.vue');
const libraryView = read('src/views/library.vue');
const router = read('src/router/index.js');
const auth = read('src/utils/auth.js');
const app = read('src/App.vue');
const notification = read('src/components/PassiveNotification.vue');
const state = read('src/store/state.js');
const mutations = read('src/store/mutations.js');
const settings = read('src/views/settings.vue');
const navbar = read('src/components/Navbar.vue');
const request = read('src/utils/request.js');
const passiveNotificationUtil = read('src/utils/passiveNotification.js');

const commitStart = loginAccount.indexOf('commitNeteaseUrlAccountProfile');
const commitEnd = loginAccount.indexOf('finishNeteaseUrlLogin', commitStart);
const commitBlock = loginAccount.slice(commitStart, commitEnd);
assert(
  commitStart >= 0 && commitEnd > commitStart,
  'missing profile commit helper'
);
assert(
  commitBlock.includes(
    "this.updateData({ key: 'loginMode', value: 'account' });"
  ) &&
    commitBlock.indexOf(
      "this.updateData({ key: 'loginMode', value: 'account' });"
    ) > commitBlock.indexOf('if (profile.userId) {'),
  'full account mode must only be committed when profile.userId exists'
);
assert(
  commitBlock.includes("this.updateData({ key: 'loginMode', value: null });"),
  'missing-profile state must clear full account mode'
);
assert(
  commitBlock.includes(
    "this.updateData({ key: 'likedSongPlaylistID', value: undefined });"
  ),
  'missing-profile state must clear stale liked playlist id'
);

const finishStart = loginAccount.indexOf('finishNeteaseUrlLogin');
const finishEnd = loginAccount.indexOf(
  'handleNeteaseUrlLoginSuccess',
  finishStart
);
const finishBlock = loginAccount.slice(finishStart, finishEnd);
assert(
  finishBlock.includes('this.showPassiveNotification(') &&
    finishBlock.includes(
      "options.reused ? '已复用 Cookie' : 'Cookie 已写入'"
    ) &&
    finishBlock.includes("this.leaveLoginPage('/library');"),
  'profile-less Netease URL login must show a passive notification and leave the login page'
);
assert(
  loginAccount.includes('showPassiveNotification(title, body)') &&
    loginAccount.includes("this.$store.commit('updatePassiveNotification'") &&
    loginAccount.includes('reused: true') &&
    loginAccount.includes('this.$router.replace({ path: fallback });'),
  'login page must use non-blocking notification state for reused-cookie messages'
);

assert(
  app.includes('import PassiveNotification') &&
    app.includes('<PassiveNotification />'),
  'passive notification must be mounted globally'
);
assert(
  state.includes('passiveNotification:') &&
    mutations.includes('updatePassiveNotification') &&
    passiveNotificationUtil.includes('showPassiveNotification') &&
    passiveNotificationUtil.includes('showLoginRequiredNotification') &&
    notification.includes('pointer-events: none;') &&
    notification.includes('class="passive-notification-layer"') &&
    notification.includes('class="passive-notification-text"') &&
    notification.includes('background: rgba(70, 70, 74, 0.72);') &&
    notification.includes('white-space: nowrap;') &&
    notification.includes('text-overflow: ellipsis;') &&
    notification.includes('left: 50%;') &&
    notification.includes('top: 50%;') &&
    notification.includes('translate(-50%, -50%)') &&
    notification.includes('transition: opacity 260ms ease'),
  'passive notification must be non-interactive, centered, fading, single-line, and gray translucent'
);

assert(
  navbar.includes('toAccountSettings()') &&
    navbar.includes("this.$router.push({ name: 'settings', query: { panel: 'account' } });") &&
    !navbar.includes("this.$router.push({ name: 'loginAccount' })"),
  'navbar login entry must open the settings account panel instead of the removed login page'
);
assert(
  settings.includes("watch:") &&
    settings.includes("'$route.query.panel'()") &&
    settings.includes('applyRouteSettingsPanel()') &&
    settings.includes('isValidSettingsPanel(panel)') &&
    settings.includes("v-model=\"neteaseUrlCookieInput\"") &&
    settings.includes('@click="createNeteaseUrlQrLogin(false)"') &&
    settings.includes('@click="startNeteaseUrlBrowserLogin"'),
  'settings must own login method selection and support the account panel route query'
);

assert(
  libraryView.includes('v-if="!hasLibraryProfile"') &&
    libraryView.includes('<template v-else>') &&
    libraryView.includes('Netease_url Cookie') &&
    libraryView.includes('会员解析和下载功能可继续使用'),
  'library must render a separate missing-profile state'
);
assert(
  libraryView.includes(
    "import { getNeteaseUrlLoginStatus } from '@/api/neteaseUrl';"
  ) &&
    libraryView.includes('restoreNeteaseUrlProfile()') &&
    libraryView.includes('getNeteaseUrlLoginStatus({ probeAccount: true })') &&
    libraryView.includes('setNeteaseUrlLoginState(profile)'),
  'library must restore reusable Netease URL cookie state without routing through the login page'
);
assert(
  libraryView.includes('if (!this.data.user?.userId)') &&
    libraryView.includes('this.clearLibraryData();') &&
    libraryView.includes(
      "this.$store.commit('updateLikedXXX', { name: 'playlists', data: [] });"
    ),
  'library must avoid stale account library data without userId'
);
assert(
  libraryView.includes('goToLikedSongsList()') &&
    libraryView.includes('if (!this.hasLibraryProfile)') &&
    libraryView.includes('this.showToast(') &&
    libraryView.includes('return;') &&
    libraryView.includes("this.$router.push({ path: '/library/liked-songs' });"),
  'liked songs entry must not route away from library when a full account profile is unavailable'
);

assert(
  auth.includes("getCookie('MUSIC_U') !== undefined &&") &&
    auth.includes("store.state.data.loginMode === 'account'"),
  'strict account login must not be widened to migrated cookie-only state'
);

const libraryRouteStart = router.indexOf("path: '/library'");
const libraryRouteEnd = router.indexOf(
  "path: '/library/liked-songs'",
  libraryRouteStart
);
const libraryRoute = router.slice(libraryRouteStart, libraryRouteEnd);
assert(
  libraryRouteStart >= 0 && libraryRouteEnd > libraryRouteStart,
  'missing library route'
);
assert(
  !libraryRoute.includes('requireLogin: true'),
  'library route must not be intercepted by the login page before it can render its own fallback'
);

assert(
  router.includes("path: '/login/account'") &&
    router.includes('redirect:') &&
    router.includes("name: 'settings'") &&
    router.includes("query: { panel: 'account' }") &&
    !router.includes("next({ path: '/login/account' })"),
  'legacy login page route must remain a compatibility redirect'
);
assert(
  router.includes("import { showLoginRequiredNotification } from '@/utils/passiveNotification';") &&
    router.includes('showLoginRequiredNotification();') &&
    router.includes('return next(false);') &&
    !router.includes("return next({ name: 'settings', query: { panel: 'account' } });") &&
    !router.includes("return next({ name: 'library' });"),
  'route guards must notify login problems without leaving the current page'
);
assert(
    request.includes("import { showLoginRequiredNotification } from '@/utils/passiveNotification';") &&
    request.includes('showLoginRequiredNotification();') &&
    request.includes('data.code === 301') &&
    !request.includes('doLogout') &&
    !request.includes("router.push({ name: 'loginAccount' })") &&
    !request.includes("router.push({ name: 'login' })"),
  'API login-expired handler must show the passive notification without routing away from home or library'
);

const syncStart = settings.indexOf('syncNeteaseUrlLoginState(result)');
const syncEnd = settings.indexOf('refreshNeteaseUrlLoginStatus', syncStart);
const syncBlock = settings.slice(syncStart, syncEnd);
assert(
  syncBlock.includes('if (!loggedIn)') &&
    syncBlock.includes('return;') &&
    !syncBlock.includes('clearNeteaseUrlLoginState();'),
  'transient backend status failures must not clear the reusable Netease URL login state'
);

console.log('Login/library state separation check passed.');
