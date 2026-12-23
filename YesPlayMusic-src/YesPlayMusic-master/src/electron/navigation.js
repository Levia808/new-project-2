export function webUrl(value) {
  try {
    const url = new URL(value);
    if ((url.protocol === 'http:' || url.protocol === 'https:') && !url.username && !url.password) return url;
  } catch {
    return null;
  }
  return null;
}

export function isLastfm(url) {
  return url?.origin === 'https://www.last.fm';
}

export function lastfmCallbackToken(url, uiOrigin) {
  if (!url || url.origin !== uiOrigin || url.pathname !== '/') return null;
  const [route, query] = url.hash.slice(1).split('?');
  if (route !== '/lastfm/callback') return null;
  const token = url.searchParams.get('token') || new URLSearchParams(query).get('token');
  return token && /^[A-Za-z0-9_-]{1,256}$/.test(token) ? token : null;
}
