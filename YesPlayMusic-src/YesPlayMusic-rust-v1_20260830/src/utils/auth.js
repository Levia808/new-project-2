import Cookies from 'js-cookie';
import { logout } from '@/api/auth';
import { getNeteaseUrlLoginStatus } from '@/api/neteaseUrl';
import store from '@/store';

const LOGIN_RESTORE_RETRY_DELAYS = [
  0, 150, 200, 300, 350, 500, 700, 2800, 5000,
];
const FAST_LOGIN_RESTORE_WAIT_MS = 2200;

function wait(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export function setCookies(string) {
  // 兼容两种分隔：网易云原生接口返回 "k=v; k=v; k=v"（单分号），
  // Netease URL 后端返回的 yesplay_cookie 也使用单分号格式。
  // 统一按单分号拆分每一段 key=value 分别写入，避免只写入第一段。
  const parts = String(string || '')
    .split(';;')
    .flatMap(segment => segment.split(';'));
  const written = [];
  parts.forEach(part => {
    const eq = part.indexOf('=');
    if (eq < 1) return;
    const key = part.slice(0, eq).trim();
    const value = part.slice(eq + 1).trim();
    if (!key || !value) return;
    document.cookie = `${key}=${value}; path=/; max-age=31536000`;
    localStorage.setItem(`cookie-${key}`, value);
    written.push(key);
  });
  return written;
}

export function getCookie(key) {
  return Cookies.get(key) ?? localStorage.getItem(`cookie-${key}`);
}

export function removeCookie(key) {
  Cookies.remove(key);
  localStorage.removeItem(`cookie-${key}`);
}

export function setNeteaseUrlLoginState(profile = {}) {
  localStorage.setItem('neteaseUrlLoginMode', 'account');
  localStorage.setItem('neteaseUrlLoginProfile', JSON.stringify(profile || {}));
}

export function clearNeteaseUrlLoginState() {
  localStorage.removeItem('neteaseUrlLoginMode');
  localStorage.removeItem('neteaseUrlLoginProfile');
}

export function isNeteaseUrlLoggedIn() {
  return localStorage.getItem('neteaseUrlLoginMode') === 'account';
}

export function unwrapNeteaseUrlPayload(result = {}) {
  return result.data || result.result || result.member || result;
}

export function normalizeNeteaseUrlProfile(result = {}) {
  const payload = unwrapNeteaseUrlPayload(result);
  return (
    payload.profile ||
    payload.account ||
    payload.member?.account_probe?.profile ||
    payload.account_probe?.profile ||
    result.profile ||
    result.account ||
    {}
  );
}

export function extractYesPlayCookie(result = {}) {
  const payload = unwrapNeteaseUrlPayload(result);
  return (
    payload.yesplay_cookie ||
    payload.yesPlayCookie ||
    payload.member?.yesplay_cookie ||
    payload.member?.yesPlayCookie ||
    result.yesplay_cookie ||
    result.yesPlayCookie ||
    ''
  );
}

export function syncYesPlayCookieFromNeteaseUrl(result = {}) {
  const cookie = extractYesPlayCookie(result);
  if (!cookie) return false;
  setCookies(cookie);
  return true;
}

export function syncNeteaseUrlLoginResult(result = {}) {
  const payload = unwrapNeteaseUrlPayload(result);
  syncYesPlayCookieFromNeteaseUrl(result);
  const loggedIn = Boolean(
    payload.loggedIn ||
      payload.logged_in ||
      payload.cookie?.ready_for_parse ||
      payload.member?.cookie?.ready_for_parse ||
      result.loggedIn ||
      result.logged_in
  );
  if (!loggedIn) return false;

  const profile = normalizeNeteaseUrlProfile(result);
  setNeteaseUrlLoginState(profile);
  store.commit('updateData', { key: 'loginMode', value: 'account' });
  if (profile.userId) {
    store.commit('updateData', { key: 'user', value: profile });
  }
  return true;
}

function getLocalLoginFallback() {
  const hasMusicU = getCookie('MUSIC_U') !== undefined;
  if (hasMusicU && store.state.data.loginMode !== 'username') {
    store.commit('updateData', { key: 'loginMode', value: 'account' });
  }
  return hasMusicU || isNeteaseUrlLoggedIn();
}

async function probeNeteaseUrlLoginWithRetry(options = {}) {
  let lastError;
  const startedAt = Date.now();
  for (const delay of LOGIN_RESTORE_RETRY_DELAYS) {
    if (delay > 0) await wait(delay);
    try {
      const result = await getNeteaseUrlLoginStatus({ probeAccount: true });
      if (syncNeteaseUrlLoginResult(result)) return true;
      lastError = new Error('Netease URL login status is not ready');
    } catch (error) {
      lastError = error;
    }
    if (
      options.allowFastFallback !== false &&
      Date.now() - startedAt >= FAST_LOGIN_RESTORE_WAIT_MS &&
      getLocalLoginFallback()
    ) {
      probeNeteaseUrlLoginWithRetry({ allowFastFallback: false }).catch(
        () => {}
      );
      return true;
    }
  }
  if (getLocalLoginFallback()) return true;
  throw lastError;
}

let restoreLoginStatePromise = null;

export function restorePersistedLoginState() {
  if (restoreLoginStatePromise) return restoreLoginStatePromise;

  if (getLocalLoginFallback()) {
    probeNeteaseUrlLoginWithRetry({ allowFastFallback: false }).catch(() => {});
    return Promise.resolve(true);
  }

  restoreLoginStatePromise = Promise.resolve()
    .then(() => {
      return probeNeteaseUrlLoginWithRetry();
    })
    .finally(() => {
      restoreLoginStatePromise = null;
    });

  return restoreLoginStatePromise;
}

// MUSIC_U 只有在账户登录的情况下才有
export function isLoggedIn() {
  return getCookie('MUSIC_U') !== undefined || isNeteaseUrlLoggedIn();
}

// 账号登录
export function isAccountLoggedIn() {
  return (
    getCookie('MUSIC_U') !== undefined &&
    store.state.data.loginMode !== 'username'
  );
}

// 用户名搜索（用户数据为只读）
export function isUsernameLoggedIn() {
  return store.state.data.loginMode === 'username';
}

// 账户登录或者用户名搜索都判断为登录，宽松检查
export function isLooseLoggedIn() {
  return isLoggedIn() || isUsernameLoggedIn();
}

export function doLogout() {
  logout();
  removeCookie('MUSIC_U');
  removeCookie('__csrf');
  clearNeteaseUrlLoginState();
  // 更新状态仓库中的用户信息
  store.commit('updateData', { key: 'user', value: {} });
  // 更新状态仓库中的登录状态
  store.commit('updateData', { key: 'loginMode', value: null });
  // 更新状态仓库中的喜欢列表
  store.commit('updateData', { key: 'likedSongPlaylistID', value: undefined });
}
