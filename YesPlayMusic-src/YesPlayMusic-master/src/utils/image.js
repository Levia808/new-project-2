export const DEFAULT_ARTIST_IMAGE_URL =
  'https://p2.music.126.net/VnZiScyynLG7atLIZ2YPkw==/18686200114669622.jpg';

const NETEASE_DEFAULT_ARTIST_IMAGE_ID = '5639395138885805.jpg';

export function toHttpsUrl(url) {
  if (typeof url !== 'string') return '';
  const trimmed = url.trim();
  if (!trimmed) return '';
  if (trimmed.startsWith('//')) return `https:${trimmed}`;
  return trimmed.replace(/^http:/, 'https:');
}

export function resizeImageUrl(url, size = 512, fallbackUrl = '') {
  const source = toHttpsUrl(url) || toHttpsUrl(fallbackUrl);
  if (!source) return '';
  if (/([?&])param=\d+y\d+/.test(source)) {
    return source.replace(/([?&])param=\d+y\d+/, `$1param=${size}y${size}`);
  }
  const separator = source.includes('?') ? '&' : '?';
  return `${source}${separator}param=${size}y${size}`;
}

export function getArtistImageSource(artist = {}) {
  const rawUrl =
    artist.img1v1Url ||
    artist.picUrl ||
    artist.avatarUrl ||
    artist.coverUrl ||
    artist.cover ||
    artist.avatarDetail?.identityIconUrl ||
    '';
  const imageUrl = toHttpsUrl(rawUrl);
  if (!imageUrl || imageUrl.endsWith(NETEASE_DEFAULT_ARTIST_IMAGE_ID)) {
    return DEFAULT_ARTIST_IMAGE_URL;
  }
  return imageUrl;
}

export function getArtistImageUrl(artist = {}, size = 512) {
  return resizeImageUrl(
    getArtistImageSource(artist),
    size,
    DEFAULT_ARTIST_IMAGE_URL
  );
}
