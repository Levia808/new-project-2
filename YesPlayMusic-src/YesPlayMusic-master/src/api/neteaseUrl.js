import { trackGlobalLoading } from '@/utils/globalLoading';

const DEFAULT_BASE_URL = 'http://127.0.0.1:51230';
const DEFAULT_REQUEST_TIMEOUT_MS = 15000;
const DEFAULT_RETRY_DELAYS_MS = [250, 500, 1000, 1500, 2500];

function readSettings() {
  try {
    return JSON.parse(localStorage.getItem('settings')) || {};
  } catch {
    return {};
  }
}

export function getServiceBaseUrl() {
  const settings = readSettings();
  const configured = (settings.neteaseUrlServiceBaseUrl ||
    localStorage.getItem('neteaseUrlServiceBaseUrl') || DEFAULT_BASE_URL).replace(/\/+$/, '');
  if (process.env.IS_ELECTRON && [DEFAULT_BASE_URL, 'http://localhost:51230'].includes(configured)) {
    return process.env.NODE_ENV === 'production' ? '/backend' : 'http://localhost:27232/backend';
  }
  return configured;
}

export function normalizeNeteaseUrlQuality(quality) {
  const value = String(quality ?? '320000');
  const mapper = {
    128000: 'standard',
    192000: 'higher',
    320000: 'exhigh',
    350000: 'lossless',
    999000: 'hires',
    flac: 'lossless',
  };
  return mapper[value] || value;
}

export function normalizeMemberCookie(cookie) {
  const value = String(cookie || '').trim();
  if (!value) return '';
  return value.includes('=') ? value : `MUSIC_U=${value};`;
}

function wait(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function isRetryableRequestError(error) {
  return (
    error?.name === 'AbortError' ||
    error?.name === 'TypeError' ||
    /failed to fetch|network|connection|timed out|timeout/i.test(
      String(error?.message || error)
    )
  );
}

function hydrateLoginCookie(payload, cookie) {
  if (!cookie || !payload || typeof payload !== 'object') return payload;
  const hydrated = { ...payload, yesplay_cookie: cookie };
  if (hydrated.member && typeof hydrated.member === 'object') {
    hydrated.member = { ...hydrated.member, yesplay_cookie: cookie };
  }
  return hydrated;
}

async function requestJson(path, options = {}) {
  return trackGlobalLoading(
    (async () => {
      const retries = Math.max(0, Number(options.retries || 0));
      const timeoutMs = Math.max(
        1000,
        Number(options.timeoutMs || DEFAULT_REQUEST_TIMEOUT_MS)
      );
      let lastError;

      for (let attempt = 0; attempt <= retries; attempt += 1) {
        let response;
        try {
          const controller =
            typeof AbortController === 'function'
              ? new AbortController()
              : null;
          const timeout = setTimeout(
            () => controller?.abort(),
            timeoutMs
          );
          try {
            response = await fetch(`${getServiceBaseUrl()}${path}`, {
              method: options.method || 'GET',
              headers: {
                'Content-Type': 'application/json',
                ...(options.headers || {}),
              },
              body: options.body ? JSON.stringify(options.body) : undefined,
              signal: controller?.signal,
            });
          } finally {
            clearTimeout(timeout);
          }

          const text = await response.text();
          let payload = {};
          try {
            payload = text ? JSON.parse(text) : {};
          } catch (error) {
            throw new Error(
              `Netease URL returned non-JSON response: ${text.slice(0, 160)}`
            );
          }

          const failed =
            !response.ok ||
            payload.success === false ||
            payload.ok === false ||
            (payload.status && Number(payload.status) >= 400) ||
            (payload.code && Number(payload.code) >= 400);

          if (failed) {
            throw new Error(
              payload.message ||
                payload.error ||
                payload.reason ||
                `Netease URL request failed: ${response.status}`
            );
          }

          const result = payload.data || payload.result || payload;
          return hydrateLoginCookie(
            result,
            response.headers.get('X-YesPlay-Cookie') || ''
          );
        } catch (error) {
          lastError = error;
          if (
            attempt >= retries ||
            !isRetryableRequestError(error) ||
            error?.name === 'AbortError'
          ) {
            throw error;
          }
          await wait(
            DEFAULT_RETRY_DELAYS_MS[
              Math.min(attempt, DEFAULT_RETRY_DELAYS_MS.length - 1)
            ]
          );
        }
      }

      throw lastError || new Error('Netease URL request failed');
    })()
  );
}

export async function resolveSongUrl(id, quality = 'lossless') {
  return requestJson('/song/url/v1', {
    method: 'POST',
    body: {
      id,
      level: normalizeNeteaseUrlQuality(quality),
    },
  });
}

export async function createDownloadTask(id, quality = 'lossless') {
  return requestJson('/api/download-task', {
    method: 'POST',
    body: {
      id,
      quality: normalizeNeteaseUrlQuality(quality),
    },
  });
}

export async function downloadSongToFile(id, quality = 'lossless') {
  return requestJson('/download', {
    method: 'POST',
    body: {
      id,
      quality: normalizeNeteaseUrlQuality(quality),
      format: 'json',
    },
  });
}

export async function getDownloadHistory(limit = 40) {
  return requestJson(
    `/api/download-history?limit=${encodeURIComponent(limit)}`
  );
}

export async function getDownloadDirectory() {
  return requestJson('/api/download-directory');
}

export async function saveDownloadDirectory(downloadsDir) {
  return requestJson('/api/download-directory', {
    method: 'POST',
    body: {
      downloads_dir: downloadsDir,
    },
  });
}

export async function openDownloadDirectory() {
  return requestJson('/api/download-directory/open', {
    method: 'POST',
  });
}

export async function getBackendHealth() {
  return requestJson('/health', { retries: 6 });
}

export async function showDownloadTaskFile(taskId) {
  return requestJson(`/api/download-task/${encodeURIComponent(taskId)}/show`, {
    method: 'POST',
  });
}

export async function retryDownloadTask(taskId) {
  return requestJson(`/api/download-task/${encodeURIComponent(taskId)}/retry`, {
    method: 'POST',
  });
}

export async function pauseDownloadTask(taskId) {
  return requestJson(`/api/download-task/${encodeURIComponent(taskId)}/pause`, {
    method: 'POST',
  });
}

export async function resumeDownloadTask(taskId) {
  return requestJson(
    `/api/download-task/${encodeURIComponent(taskId)}/resume`,
    {
      method: 'POST',
    }
  );
}

export async function saveMemberCookie(cookie, options = {}) {
  return requestJson('/api/member-cookie', {
    method: 'POST',
    body: {
      cookie: normalizeMemberCookie(cookie),
      verify_parse: options.verifyParse !== false,
      level: normalizeNeteaseUrlQuality(options.level || 'lossless'),
      song_id: options.songId || '33894312',
    },
  });
}

export async function getMemberCookieState() {
  return requestJson('/api/member-cookie');
}

export async function clearMemberCookie() {
  return requestJson('/api/member-cookie', {
    method: 'DELETE',
  });
}

export async function getNeteaseUrlLoginStatus(options = {}) {
  const probe = options.probeAccount === false ? 'false' : 'true';
  return requestJson(`/api/login/status?probe_account=${probe}`, {
    retries: 5,
  });
}

export async function createQrLogin(options = {}) {
  return requestJson('/api/qr-login/create', {
    method: 'POST',
    retries: 6,
    body: {
      force_login: Boolean(options.forceLogin),
    },
  });
}

export async function checkQrLogin(qr, options = {}) {
  return requestJson('/api/qr-login/status', {
    method: 'POST',
    retries: 3,
    body: {
      qr_key: qr.qrKey || qr.qr_key || qr.key,
      qr_provider: qr.qrProvider || qr.qr_provider || qr.provider,
      probe_account: options.probeAccount !== false,
      verify_parse: options.verifyParse !== false,
      level: normalizeNeteaseUrlQuality(options.level || 'lossless'),
      song_id: options.songId || '33894312',
    },
  });
}

export async function waitQrLogin(qr, options = {}) {
  return requestJson('/api/qr-login/wait', {
    method: 'POST',
    timeoutMs: 320000,
    body: {
      qr_key: qr.qrKey || qr.qr_key || qr.key,
      qr_provider: qr.qrProvider || qr.qr_provider || qr.provider,
      probe_account: options.probeAccount !== false,
      verify_parse: options.verifyParse !== false,
      level: normalizeNeteaseUrlQuality(options.level || 'lossless'),
      song_id: options.songId || '33894312',
      timeout: options.timeout || 180,
      interval: options.interval || 2,
    },
  });
}

export async function startBrowserCookieLogin(options = {}) {
  return requestJson('/api/member-cookie/browser-login', {
    method: 'POST',
    timeoutMs: 650000,
    body: {
      browser_timeout: options.timeout || 240,
      browser_url: options.url || 'https://music.163.com/#/login',
      probe_account: options.probeAccount !== false,
      verify_parse: options.verifyParse !== false,
      level: normalizeNeteaseUrlQuality(options.level || 'lossless'),
      song_id: options.songId || '33894312',
    },
  });
}

export async function memberCookiePreflight(options = {}) {
  return requestJson('/api/member-cookie/preflight', {
    method: 'POST',
    body: {
      cookie: options.cookie
        ? normalizeMemberCookie(options.cookie)
        : undefined,
    },
  });
}

export async function getQualityProfiles() {
  const info = await requestJson('/api/info');
  return info.quality_profiles || [];
}

export async function getSongQualityAvailability(songId, options = {}) {
  return requestJson('/api/song/quality-availability', {
    method: 'POST',
    body: {
      song_id: songId,
      level: normalizeNeteaseUrlQuality(options.level || 'lossless'),
    },
  });
}
