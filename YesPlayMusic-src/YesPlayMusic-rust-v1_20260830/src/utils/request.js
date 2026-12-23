import { getCookie, isNeteaseUrlLoggedIn } from '@/utils/auth';
import { endGlobalLoading, startGlobalLoading } from '@/utils/globalLoading';
import axios from 'axios';

const DEFAULT_ELECTRON_API_URL = 'http://127.0.0.1:27232/api';
const DEFAULT_ELECTRON_API_URL_DEV = 'http://127.0.0.1:10754';
const DEFAULT_WEB_API_URL = '/api';

let baseURL = '';
// Web 和 Electron 跑在不同端口避免同时启动时冲突
if (process.env.IS_ELECTRON) {
  if (process.env.NODE_ENV === 'production') {
    baseURL = process.env.VUE_APP_ELECTRON_API_URL || DEFAULT_ELECTRON_API_URL;
  } else {
    baseURL =
      process.env.VUE_APP_ELECTRON_API_URL_DEV || DEFAULT_ELECTRON_API_URL_DEV;
  }
} else {
  baseURL = process.env.VUE_APP_NETEASE_API_URL || DEFAULT_WEB_API_URL;
}

const service = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 15000,
});

function readSettings() {
  try {
    return JSON.parse(localStorage.getItem('settings')) || {};
  } catch {
    return {};
  }
}

function getNeteaseUrlBaseURL() {
  return (
    readSettings().neteaseUrlServiceBaseUrl ||
    localStorage.getItem('neteaseUrlServiceBaseUrl') ||
    'http://127.0.0.1:51230'
  ).replace(/\/+$/, '');
}

const NETEASE_URL_COMPATIBLE_PATHS = new Set([
  '/album/sublist',
  '/api/album/sublist',
  '/api/likelist',
  '/api/mv/sublist',
  '/api/user/account',
  '/api/user/playlist',
  '/api/user/record',
  '/artist/sublist',
  '/likelist',
  '/mv/sublist',
  '/user/account',
  '/user/playlist',
  '/user/record',
]);

function shouldUseNeteaseUrlBridge(config) {
  const path = String(config.url || '').split('?')[0];
  return (
    config.__skipNeteaseUrlBridge !== true &&
    isNeteaseUrlLoggedIn() &&
    getCookie('MUSIC_U') === undefined &&
    NETEASE_URL_COMPATIBLE_PATHS.has(path)
  );
}

function getMusicUCookieParam() {
  const musicU = getCookie('MUSIC_U');
  if (musicU === undefined || musicU === null || musicU === '') return '';
  return `MUSIC_U=${musicU};`;
}

service.interceptors.request.use(function (config) {
  startGlobalLoading();
  if (!config.params) config.params = {};
  if (shouldUseNeteaseUrlBridge(config)) {
    config.baseURL = getNeteaseUrlBaseURL();
    config.__neteaseUrlBridge = true;
  }
  if (baseURL.length) {
    const musicUCookie = getMusicUCookieParam();
    if (baseURL[0] !== '/' && musicUCookie) {
      config.params.cookie = musicUCookie;
    }
  } else {
    console.error("You must set up the baseURL in the service's config");
  }

  if (!process.env.IS_ELECTRON && !config.url.includes('/login')) {
    config.params.realIP = '211.161.244.70';
  }

  // Force real_ip
  const settings = readSettings();
  const enableRealIP = settings.enableRealIP;
  const realIP = settings.realIP;
  if (process.env.VUE_APP_REAL_IP) {
    config.params.realIP = process.env.VUE_APP_REAL_IP;
  } else if (enableRealIP) {
    config.params.realIP = realIP;
  }

  const proxy = settings.proxyConfig || {};
  if (['HTTP', 'HTTPS'].includes(proxy.protocol)) {
    config.params.proxy = `${proxy.protocol}://${proxy.server}:${proxy.port}`;
  }

  return config;
});

service.interceptors.response.use(
  response => {
    endGlobalLoading();
    const res = response.data;
    if (
      response.config?.__neteaseUrlBridge &&
      res &&
      typeof res === 'object' &&
      res.success !== false
    ) {
      return res.data ?? res.result ?? res;
    }
    return res;
  },
  async error => {
    endGlobalLoading();
    /** @type {import('axios').AxiosResponse | null} */
    let response;
    let data;
    if (error === 'TypeError: baseURL is undefined') {
      response = error;
      data = error;
      console.error("You must set up the baseURL in the service's config");
    } else if (error.response) {
      response = error.response;
      data = response.data;
    }

    if (response && typeof data === 'object' && data.code === 301) {
      console.warn('Token has expired or account probe needs login.');
    }
    if (error.config?.rejectOnError) throw error;
  }
);

export default service;
