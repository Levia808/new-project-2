const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const app = read('src', 'App.vue');
const main = read('src', 'main.js');
const progressiveImage = read('src', 'components', 'ProgressiveImage.vue');
const cover = read('src', 'components', 'Cover.vue');
const trackListItem = read('src', 'components', 'TrackListItem.vue');
const squareLayouts = read('src', 'utils', 'squareLoaderLayouts.js');

assert(
  !app.includes('global-loading-indicator') &&
    !app.includes('global-loading-fade') &&
    !app.includes('globalLoadingSlide') &&
    !main.includes('@/assets/css/nprogress.css') &&
    main.includes("['start', 'done', 'inc', 'set'].forEach") &&
    main.includes('NProgress[method] = () => NProgress'),
  'Visible global loading bars must be removed and NProgress must be disabled so content layout can appear first'
);

assert(
  progressiveImage.includes("name: 'ProgressiveImage'") &&
    progressiveImage.includes(':class="{') &&
    progressiveImage.includes('is-loaded') &&
    progressiveImage.includes('previewSrc') &&
    progressiveImage.includes('createPreviewSrc') &&
    progressiveImage.includes('@load="handleLoad"') &&
    progressiveImage.includes('@error="handleError"'),
  'ProgressiveImage must expose preview, loaded, and error states driven by native image events'
);

assert(
  progressiveImage.includes('aspect-ratio: 1 / 1') &&
    progressiveImage.includes('progressive-image__preview') &&
    progressiveImage.includes('image-rendering: pixelated') &&
    progressiveImage.includes('param=32y32') &&
    progressiveImage.includes('filter: blur(18px)') &&
    progressiveImage.includes('getSquareLoaderLayout') &&
    progressiveImage.includes('isSquareLoaderVariant') &&
    progressiveImage.includes('mosaicRevealPreset') &&
    progressiveImage.includes('progressive-image__mosaic') &&
    progressiveImage.includes('showMosaicLoader()') &&
    progressiveImage.includes('mosaicRevealComplete') &&
    progressiveImage.includes('HIGH_RES_CLEAR_DURATION') &&
    progressiveImage.includes('HIGH_RES_CLEAR_FALLBACK_DELAY') &&
    progressiveImage.includes('scheduleMosaicRevealComplete()') &&
    progressiveImage.includes('@transitionend="handleImageTransitionEnd"') &&
    progressiveImage.includes("event.propertyName !== 'filter'") &&
    progressiveImage.includes('progressiveMosaicWaiting') &&
    progressiveImage.includes('infinite') &&
    !/<span[\s\S]*class="progressive-image__mosaic"[\s\S]*!loaded/.test(
      progressiveImage
    ) &&
    progressiveImage.includes('!this.errored') &&
    !progressiveImage.includes('progressiveMosaicClear') &&
    progressiveImage.includes('transition:') &&
    progressiveImage.includes('cubic-bezier(0.22, 0.9, 0.25, 1)') &&
    !progressiveImage.includes('progressive-image__fx') &&
    !progressiveImage.includes('background-size: 12px 12px'),
  'ProgressiveImage must reserve layout and keep animating its low-resolution mosaic until the high-resolution image has finished clearing from blur'
);

assert(
  squareLayouts.includes("'square-5'") &&
    squareLayouts.includes("'square-11'") &&
    squareLayouts.includes("'square-12'") &&
    squareLayouts.includes('getSquareLoaderLayout') &&
    squareLayouts.includes('isSquareLoaderVariant'),
  'Square 5, Square 11, and Square 12 reveal order must be shared by loaders and progressive image clearing'
);

assert(
  cover.includes(
    "import ProgressiveImage from '@/components/ProgressiveImage.vue'"
  ) &&
    cover.includes('components: { ProgressiveImage }') &&
    /<ProgressiveImage[\s\S]*?:src="imageUrl"/.test(cover) &&
    !cover.includes('<img :src="imageUrl"'),
  'Card covers must use ProgressiveImage instead of blocking on plain img tags'
);

assert(
  trackListItem.includes(
    "import ProgressiveImage from '@/components/ProgressiveImage.vue'"
  ) &&
    trackListItem.includes('ProgressiveImage') &&
    trackListItem.includes('class="track-cover"') &&
    trackListItem.includes('@click.native="goToAlbum"') &&
    !trackListItem.includes('<img\n      v-if="!isAlbum"'),
  'Track list thumbnails must use ProgressiveImage while preserving album navigation'
);

console.log('Progressive image loading check passed.');
