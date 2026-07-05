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
const settings = read('src/views/settings.vue');
const auth = read('src/utils/auth.js');
const backend = read('../../Netease_url-main/main.py');

assert(
  backend.includes("def _yesplay_cookie_text(") &&
    backend.includes("'yesplay_cookie': api_service._yesplay_cookie_text()") &&
    backend.includes("response_data['yesplay_cookie'] = yesplay_cookie") &&
    backend.includes("response_data['yesplay_cookie'] = api_service._yesplay_cookie_text(cookies)"),
  'backend QR/reuse/status responses must expose a local YesPlayMusic cookie bridge'
);

assert(
  loginAccount.includes('extractYesPlayCookie(result = {})') &&
    loginAccount.includes('syncYesPlayCookieFromNeteaseUrl(result = {})') &&
    loginAccount.includes('setCookies(cookie);') &&
    loginAccount.includes('this.syncYesPlayCookieFromNeteaseUrl(result);') &&
    loginAccount.includes('this.syncYesPlayCookieFromNeteaseUrl(status);'),
  'initial QR login must hydrate YesPlayMusic cookies from the Netease URL backend response'
);

assert(
  settings.includes("getCookie,") &&
    settings.includes("setCookies,") &&
    settings.includes("yesPlayMusicAccountStatus: '") &&
    settings.includes('YesPlayMusic 账号状态') &&
    settings.includes('Netease URL Cookie 状态') &&
    settings.includes('登录策略'),
  'settings must show separate YesPlayMusic and Netease URL login states plus a strategy'
);

assert(
  settings.includes('formatYesPlayMusicAccountState()') &&
    settings.includes('getYesPlayMusicAccountReady()') &&
    settings.includes('getNeteaseUrlCookieReady(result = {})') &&
    settings.includes('reportCombinedLoginState(result = {}, showToast = true)') &&
    settings.includes("if (!this.getYesPlayMusicAccountReady())") &&
    settings.includes('已持有 MUSIC_U，待同步账号资料') &&
    settings.includes('YesPlayMusic 账号异常：') &&
    settings.includes('Netease URL Cookie 异常：') &&
    settings.includes('登录状态正常：YesPlayMusic 与 Netease URL 均可用'),
  'settings must report only the genuinely unhealthy side of the dual login state'
);

assert(
  settings.includes('this.syncYesPlayCookieFromNeteaseUrl(result);') &&
    settings.includes('this.reportCombinedLoginState(result, showToast);') &&
    settings.includes('this.reportCombinedLoginState(result.member || result, true);'),
  'settings login paths must sync both states and report combined state'
);

assert(
  auth.includes('getCookie(key)') &&
    auth.includes("localStorage.getItem(`cookie-${key}`)"),
  'YesPlayMusic login state must continue reading localStorage cookie fallback'
);

console.log('Dual login state check passed.');
