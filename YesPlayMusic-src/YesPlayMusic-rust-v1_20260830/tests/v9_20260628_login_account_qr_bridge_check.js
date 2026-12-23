const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assertContains(content, text, label) {
  if (!content.includes(text)) {
    throw new Error(`${label} missing: ${text}`);
  }
}

function assertNotContains(content, text, label) {
  if (content.includes(text)) {
    throw new Error(`${label} should not remain: ${text}`);
  }
}

const loginAccount = read('src/views/loginAccount.vue');
const settings = read('src/views/settings.vue');
const router = read('src/router/index.js');
const navbar = read('src/components/Navbar.vue');

assertContains(
  router,
  "path: '/login/account'",
  'legacy account login route remains declared'
);
assertContains(
  router,
  "query: { panel: 'account' }",
  'legacy account login route redirects to settings account panel'
);
assertContains(
  navbar,
  "this.$router.push({ name: 'settings', query: { panel: 'account' } });",
  'navbar login entry opens settings account panel'
);
assertContains(
  router,
  'showLoginRequiredNotification();',
  'login-required guard reports with the passive notification'
);
assertContains(
  router,
  'return next(false);',
  'login-required guard keeps the current page active'
);
assertNotContains(
  router,
  "return next({ name: 'settings', query: { panel: 'account' } });",
  'login-required guard must not auto-open account settings'
);
assertContains(
  settings,
  'v-show="activeSettingsPanel === \'account\'"',
  'account settings panel remains available'
);
assertContains(
  settings,
  'v-model="neteaseUrlCookieInput"',
  'settings account panel exposes Cookie / MUSIC_U login'
);
assertContains(
  settings,
  '@click="createNeteaseUrlQrLogin(false)"',
  'settings account panel exposes backend QR login'
);
assertContains(
  settings,
  '@click="startNeteaseUrlBrowserLogin"',
  'settings account panel exposes browser login'
);
assertContains(
  settings,
  'getNeteaseUrlLoginStatus,',
  'settings account panel can read backend login state'
);
assertContains(
  settings,
  'createQrLogin,',
  'settings account panel uses Netease URL QR creation'
);
assertContains(
  settings,
  'checkQrLogin,',
  'settings account panel uses Netease URL QR polling'
);
assertContains(
  loginAccount,
  'createQrLogin,',
  'Netease URL QR creation import'
);
assertContains(loginAccount, 'checkQrLogin,', 'Netease URL QR polling import');
assertContains(
  loginAccount,
  'getNeteaseUrlLoginStatus,',
  'Netease URL post-login status import'
);
assertContains(
  loginAccount,
  'setCookies, setNeteaseUrlLoginState',
  'migrated login state setter import'
);
assertNotContains(
  loginAccount,
  'loginQrCodeKey',
  'legacy YesPlayMusic QR key API'
);
assertNotContains(
  loginAccount,
  'loginQrCodeCheck',
  'legacy YesPlayMusic QR polling API'
);
assertNotContains(loginAccount, "from 'qrcode'", 'local QR renderer');
assertContains(
  loginAccount,
  'return createQrLogin({ forceLogin: false })',
  'QR creation uses backend login chain'
);
assertContains(
  loginAccount,
  'result.qr_image ||',
  'login page displays backend-provided QR image'
);
assertContains(
  loginAccount,
  'probeAccount: false',
  'QR polling avoids rolling back fresh cookie during scan'
);
assertContains(
  loginAccount,
  'verifyParse: true',
  'QR polling asks backend to verify parse/download readiness'
);
assertContains(
  loginAccount,
  'this.handleNeteaseUrlLoginSuccess(result.member || result)',
  'QR success uses migrated login handler'
);
assertContains(
  loginAccount,
  'setNeteaseUrlLoginState(profile)',
  'QR success persists migrated account state'
);
assertContains(
  loginAccount,
  'commitNeteaseUrlAccountProfile(profile = {})',
  'QR success separates Netease URL cookie state from full account state'
);
assertContains(
  loginAccount,
  'if (profile.userId) {',
  'QR success only activates full account mode when account profile is available'
);
assertContains(
  loginAccount,
  "this.leaveLoginPage('/library')",
  'QR success without a profile leaves the login page without blocking the library'
);
assertContains(
  loginAccount,
  "this.$router.push({ path: '/library' })",
  'QR success with a profile can still enter library'
);
assertContains(
  loginAccount,
  'this.getQrCodeKey();',
  'returning to QR mode regenerates a fresh backend QR'
);

console.log('Settings account login bridge check passed.');
