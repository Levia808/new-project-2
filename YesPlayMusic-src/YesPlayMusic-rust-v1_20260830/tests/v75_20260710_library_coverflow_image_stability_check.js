const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const library = read('src', 'views', 'library.vue');
const progressiveImage = read('src', 'components', 'ProgressiveImage.vue');

assert(
  library.includes(
    "import ProgressiveImage from '@/components/ProgressiveImage.vue'"
  ) &&
    library.includes('components: { ProgressiveImage }') &&
    /<ProgressiveImage[\s\S]*class="cover-progressive-image"[\s\S]*:src="coverHighResSrc\(entry\.item\)"[\s\S]*loader-variant="mosaic"/.test(
      library
    ),
  'Library Cover Flow cards with artwork must reuse the same ProgressiveImage mosaic loader as playlist covers'
);

assert(
  /<ProgressiveImage[\s\S]*loading="eager"[\s\S]*:eager="true"[\s\S]*:keep-preview-fallback="true"/.test(
    library
  ),
  'Visible Library Cover Flow ProgressiveImage instances must load eagerly and keep the preview fallback to avoid decode gaps when they move to center'
);

assert(
  /<template v-if="entry\.item\.cover">[\s\S]*<img[\s\S]*class="cover-preview-static"[\s\S]*:src="coverPreviewSrc\(entry\.item\)"[\s\S]*loading="eager"[\s\S]*<ProgressiveImage/.test(
    library
  ) &&
    library.includes('coverPreviewSrc(item)') &&
    library.includes('this.resizeCover(item.cover, 96)'),
  'Cover Flow cards must keep a lightweight real cover preview under staged high-resolution artwork instead of a flat color or gradient placeholder'
);

assert(
  !library.includes('class="cover-preview-image"') &&
    !library.includes('class="cover-mosaic-loader"') &&
    !library.includes('class="cover-mosaic-tile"') &&
    !library.includes('class="cover-hires-image"') &&
    !library.includes('coverProgressiveMosaic') &&
    !library.includes('coverImageLoadedByKey'),
  'Library Cover Flow must not keep a hand-rolled cover loader beside ProgressiveImage'
);

assert(
  library.includes('const FLOW_VISIBLE_CARD_RADIUS = 4;') &&
    library.includes('const FLOW_IMMEDIATE_COVER_IMAGE_RADIUS = 1;') &&
    library.includes('const FLOW_STAGED_COVER_IMAGE_RADIUS = 3;') &&
    library.includes('const FLOW_COVER_IMAGE_BATCH_DELAY = 130;') &&
    library.includes('const FLOW_COVER_IMAGE_IDLE_DELAY = 160;') &&
    library.includes('let slot = -FLOW_VISIBLE_CARD_RADIUS') &&
    library.includes('slot <= FLOW_VISIBLE_CARD_RADIUS') &&
    library.includes('shouldPauseCoverImageQueue()') &&
    /shouldRenderCoverImage\(index\)\s*{[\s\S]*const key = this\.coverImageKeyForIndex\(index\);[\s\S]*if \(this\.shouldPauseCoverImageQueue\(\)\) {[\s\S]*return Boolean\(key && this\.coverImageRenderKeys\[key\]\);[\s\S]*}[\s\S]*if \(this\.isImmediateCoverImage\(index\)\) return true;/.test(
      library
    ) &&
    library.includes('const paused = this.shouldPauseCoverImageQueue();') &&
    library.includes('distance <= FLOW_IMMEDIATE_COVER_IMAGE_RADIUS') &&
    library.includes('if (!paused || this.coverImageRenderKeys[key])') &&
    library.includes('scheduleCoverImageRenderQueue()') &&
    library.includes('coverImageRenderKeys') &&
    library.includes('this.$set(this.coverImageRenderKeys, key, true)') &&
    library.includes('FLOW_COVER_IMAGE_BATCH_DELAY') &&
    library.includes('FLOW_COVER_IMAGE_IDLE_DELAY'),
  'Cover Flow must show more cards while staging outer cover image loading only after motion is idle so scrolling stays smooth'
);

assert(
  /\.cover-progressive-image\s*{[\s\S]*position:\s*absolute;[\s\S]*inset:\s*0;[\s\S]*z-index:\s*2;[\s\S]*width:\s*100%;[\s\S]*height:\s*100%;[\s\S]*border-radius:\s*inherit;[\s\S]*}/.test(
    library
  ) && /\.cover-preview-static\s*{[\s\S]*z-index:\s*1;/.test(library),
  'Library Cover Flow ProgressiveImage must fill the cover surface above the real low-resolution preview instead of exposing the fallback background'
);

assert(
  progressiveImage.includes('progressive-image__preview') &&
    progressiveImage.includes('progressive-image__mosaic') &&
    progressiveImage.includes('progressiveMosaicWaiting') &&
    progressiveImage.includes('showMosaicLoader()') &&
    progressiveImage.includes('mosaicRevealComplete') &&
    progressiveImage.includes('HIGH_RES_CLEAR_DURATION') &&
    progressiveImage.includes('scheduleMosaicRevealComplete()') &&
    progressiveImage.includes('is-mosaic-reveal-complete') &&
    !/<span[\s\S]*class="progressive-image__mosaic"[\s\S]*!loaded/.test(
      progressiveImage
    ) &&
    progressiveImage.includes('!this.errored') &&
    !progressiveImage.includes('progressiveMosaicClear') &&
    progressiveImage.includes('createPreviewSrc') &&
    progressiveImage.includes('param=32y32') &&
    progressiveImage.includes('keepPreviewFallback') &&
    progressiveImage.includes("'keep-preview-fallback': keepPreviewFallback") &&
    /\.is-loaded\.keep-preview-fallback\s*{\s*\.progressive-image__preview\s*{\s*opacity:\s*1;/.test(
      progressiveImage
    ),
  'ProgressiveImage must keep animating the playlist-cover mosaic until the high-resolution image has cleared from blur while allowing Cover Flow to keep a no-flicker preview fallback'
);

assert(
  !library.includes('.cover-art::before') &&
    !library.includes('class="cover-fallback"') &&
    !library.includes('.cover-fallback') &&
    !library.includes('repeating-linear-gradient(') &&
    !library.includes('--fallback-hue') &&
    !/\.cover-art\s*{[\s\S]*?linear-gradient\(/.test(library) &&
    /\.cover-progressive-image\.is-error\s*{[\s\S]*background:\s*transparent;[\s\S]*}/.test(
      library
    ),
  'Library Cover Flow artwork must not add pale grid lines, solid fallback cards, or color-gradient placeholders over album covers'
);

assert(
  !/\.coverflow\.is-moving \.cover-preview-image|\.coverflow\.is-moving \.cover-hires-image/.test(
    library
  ),
  'Library Cover Flow must not override ProgressiveImage internals during movement'
);

console.log('Library Cover Flow image stability check passed.');
