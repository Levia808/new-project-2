const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const circleLoader = read('src', 'components', 'CircleLoader.vue');
const progressiveImage = read('src', 'components', 'ProgressiveImage.vue');
const cover = read('src', 'components', 'Cover.vue');
const artist = read('src', 'views', 'artist.vue');
const artistMV = read('src', 'views', 'artistMV.vue');

assert(
  circleLoader.includes("name: 'CircleLoader'") &&
    circleLoader.includes('circle-loader__dot') &&
    circleLoader.includes('circleLoaderPulse'),
  'Circle 1 loader must exist as a Vue component'
);

assert(
  progressiveImage.includes("import CircleLoader from '@/components/CircleLoader.vue'") &&
    progressiveImage.includes("loaderVariant === 'circle-1'") &&
    progressiveImage.includes('showCircleLoader') &&
    progressiveImage.includes('progressive-image__circle-loader'),
  'ProgressiveImage must support the circle-1 loader variant'
);

assert(
  cover.includes(':loader-variant="imageLoaderVariant"') &&
    cover.includes("return this.type === 'artist' ? 'circle-1' : 'mosaic'"),
  'artist cards must use Circle 1 while other covers keep mosaic loading'
);

assert(
  artist.includes('loader-variant="circle-1"') &&
    artist.includes('class="artist-avatar"'),
  'artist detail avatar must use Circle 1 loading'
);

assert(
  artistMV.includes("import ProgressiveImage from '@/components/ProgressiveImage.vue'") &&
    artistMV.includes('loader-variant="circle-1"') &&
    artistMV.includes('avatarImageStyle()'),
  'artist MV header avatar must use ProgressiveImage with Circle 1 loading'
);

console.log('Artist circle loader check passed.');
