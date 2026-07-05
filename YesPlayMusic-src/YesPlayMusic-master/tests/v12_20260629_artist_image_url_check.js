const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const imageUtils = read('src', 'utils', 'image.js');
const coverRow = read('src', 'components', 'CoverRow.vue');
const cover = read('src', 'components', 'Cover.vue');
const artistView = read('src', 'views', 'artist.vue');
const artistMvView = read('src', 'views', 'artistMV.vue');

assert(
  imageUtils.includes('DEFAULT_ARTIST_IMAGE_URL') &&
    imageUtils.includes('getArtistImageUrl') &&
    imageUtils.includes('resizeImageUrl') &&
    imageUtils.includes('img1v1Url') &&
    imageUtils.includes('picUrl') &&
    imageUtils.includes('avatarUrl') &&
    imageUtils.includes('coverUrl'),
  'image helper must normalize artist image fields and expose a default fallback'
);

assert(
  imageUtils.includes("source.includes('?') ? '&' : '?'") &&
    imageUtils.includes("replace(/^http:/, 'https:')") &&
    imageUtils.includes("startsWith('//')"),
  'image helper must preserve query strings and normalize HTTP/protocol-relative image URLs'
);

assert(
  coverRow.includes("import { getArtistImageUrl, resizeImageUrl } from '@/utils/image'") &&
    coverRow.includes("if (this.type === 'artist') return getArtistImageUrl(item, 512)") &&
    !coverRow.includes('undefined?param=512y512'),
  'artist cards must use safe artist image URLs and avoid undefined image params'
);

assert(
  cover.includes("styles.width = '100%'") &&
    cover.includes('.cover-container') &&
    cover.includes('width: 100%;') &&
    cover.includes("if (this.type === 'artist') styles.borderRadius = '50%'"),
  'artist cover images must keep a stable width so round avatars do not collapse'
);

assert(
  artistView.includes("import ProgressiveImage from '@/components/ProgressiveImage.vue'") &&
    artistView.includes("import { DEFAULT_ARTIST_IMAGE_URL, getArtistImageUrl } from '@/utils/image'") &&
    artistView.includes('<ProgressiveImage') &&
    artistView.includes('artistImageUrl()') &&
    artistView.includes('return getArtistImageUrl(this.artist, 1024)') &&
    !artistView.includes('artist.img1v1Url | resizeImage(1024)'),
  'artist detail header must use ProgressiveImage with safe artist fallback URL'
);

assert(
  artistMvView.includes("import { getArtistImageUrl } from '@/utils/image'") &&
    artistMvView.includes(':src="artistImageUrl"') &&
    artistMvView.includes('artistImageUrl()') &&
    !artistMvView.includes('artist.img1v1Url | resizeImage(1024)'),
  'artist MV page avatar must use safe artist fallback URL'
);

console.log('Artist image URL check passed.');
