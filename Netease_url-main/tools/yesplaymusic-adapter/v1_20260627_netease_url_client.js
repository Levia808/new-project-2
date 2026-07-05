const DEFAULT_BASE_URL = 'http://127.0.0.1:51230';

function getServiceBaseUrl() {
  if (typeof localStorage !== 'undefined') {
    return localStorage.getItem('neteaseUrlServiceBaseUrl') || DEFAULT_BASE_URL;
  }
  return DEFAULT_BASE_URL;
}

async function requestJson(path, options = {}) {
  const baseUrl = getServiceBaseUrl().replace(/\/+$/, '');
  const response = await fetch(`${baseUrl}${path}`, {
    method: options.method || 'GET',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const text = await response.text();
  let payload = {};
  try {
    payload = text ? JSON.parse(text) : {};
  } catch (error) {
    throw new Error(`Netease URL 返回了非 JSON 响应: ${text.slice(0, 160)}`);
  }
  if (!response.ok || (payload.status && payload.status >= 400)) {
    throw new Error(payload.message || payload.error || `Netease URL 请求失败: ${response.status}`);
  }
  return payload.data || payload.result || payload;
}

export async function resolveSongUrl(id, level = 'lossless') {
  return requestJson('/song/url/v1', {
    method: 'POST',
    body: { id, level },
  });
}

export async function resolveSongDetail(id) {
  return requestJson('/song/detail', {
    method: 'POST',
    body: { ids: id },
  });
}

export async function createDownloadTask(id, quality = 'lossless') {
  return requestJson('/api/download-task', {
    method: 'POST',
    body: { id, quality },
  });
}

export async function downloadSongToFile(id, quality = 'lossless') {
  return requestJson('/download', {
    method: 'POST',
    body: { id, quality, format: 'json' },
  });
}

export async function getDownloadHistory(limit = 40) {
  return requestJson(`/api/download-history?limit=${encodeURIComponent(limit)}`);
}

export async function saveMemberCookie(cookie, options = {}) {
  return requestJson('/api/member-cookie', {
    method: 'POST',
    body: {
      cookie,
      verify_parse: options.verifyParse !== false,
      level: options.level || 'lossless',
      song_id: options.songId || '33894312',
    },
  });
}

export async function getMemberCookieState() {
  return requestJson('/api/member-cookie');
}

export async function getQualityProfiles() {
  return requestJson('/api/info').then((info) => info.quality_profiles || []);
}

export function setServiceBaseUrl(baseUrl) {
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem('neteaseUrlServiceBaseUrl', baseUrl || DEFAULT_BASE_URL);
  }
}
