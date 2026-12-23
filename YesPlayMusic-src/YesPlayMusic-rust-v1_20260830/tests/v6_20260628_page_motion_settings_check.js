const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'src', 'App.vue'), 'utf8');
const settings = fs.readFileSync(
  path.join(root, 'src', 'views', 'settings.vue'),
  'utf8'
);
const initLocalStorage = fs.readFileSync(
  path.join(root, 'src', 'store', 'initLocalStorage.js'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  app.includes(':name="pageTransitionName"') &&
    app.includes(':css="pageMotionEnabled"') &&
    app.includes(':duration="pageTransitionDuration"') &&
    app.includes('mode="out-in"') &&
    app.includes(':key="$route.fullPath"') &&
    app.includes('appear'),
  'App must wrap routed pages in a configurable transition'
);

assert(
  !app.includes('showLoadingAnimation') &&
    !app.includes('app-loader-shell') &&
    !app.includes('loader-fade') &&
    !app.includes('appLoaderBar') &&
    !app.includes('appLoaderPulse') &&
    !app.includes('appLoaderSkeleton') &&
    !app.includes('--loading-motion-duration') &&
    !app.includes("import SquareLoader from './components/SquareLoader.vue'") &&
    !app.includes('<SquareLoader') &&
    !app.includes('loadingAnimationStyle'),
  'App must not render a top-level loading animation that can cover the navbar'
);

assert(
  app.includes("['fade', 'scale'].includes(preset)") &&
    app.includes("'page-motion-slide'") &&
    app.includes('.page-motion-slide-enter-active') &&
    app.includes('.page-motion-scale-enter'),
  'App must expose isolated page-motion transition presets'
);

assert(
  app.includes('.slide-up-enter-active') &&
    !app.includes('pageTransitionName() {\n      return \'slide-up\''),
  'Page motion must not reuse the player lyrics slide-up transition'
);

[
  'pageMotionEnabled',
  'pageMotionPreset',
  'pageMotionDuration',
  'pageMotionDistance',
  'pageMotionScale',
  'pageLayeredMotionEnabled',
  'loadingMotionPreset',
  'loadingMotionDuration',
  'scrollLayerMotionEnabled',
  'scrollLayerMotionThreshold',
  'scrollLayerMotionDistance',
].forEach(key => {
  assert(
    initLocalStorage.includes(`${key}:`),
    `initLocalStorage must define default ${key}`
  );
  assert(
    settings.includes(`${key}: {`) || settings.includes(`v-model="${key}"`),
    `settings view must expose ${key}`
  );
});

assert(
  app.includes('pageLayeredMotionEnabled()') &&
    app.includes('scrollLayerMotionEnabled()') &&
    app.includes('@keyframes pageLayerFloatIn') &&
    !app.includes('handleScrollLayerMotion()') &&
    !app.includes('scroll-motion-fast-down') &&
    !app.includes('scroll-motion-fast-up') &&
    !app.includes('@keyframes scrollLayerFadeInDown') &&
    !app.includes('@keyframes scrollLayerFadeInUp'),
  'App must keep routed content entry layering but must not apply scroll-triggered layer motion'
);

assert(
  !app.includes('speed < this.scrollLayerMotionThreshold') &&
    !app.includes('Math.abs(delta) < 24') &&
    !app.includes('if (delta === 0) return') &&
    !app.includes('scrollMotionUntil') &&
    !app.includes('scrollMotionSessionClass') &&
    !app.includes('scrollMotionSessionUntil') &&
    !app.includes('scheduleScrollMotionSessionEnd') &&
    !app.includes('scheduleScrollMotionClear'),
  'Scroll layer motion runtime state and timers must be removed'
);

assert(
  settings.includes("key: 'motion'") &&
    settings.includes("activeSettingsPanel === 'motion'") &&
    settings.includes("updateSettings', {\n          key: 'pageMotionDuration'") &&
    settings.includes('v-model="pageLayeredMotionEnabled"') &&
    settings.includes('loadingMotionPresets()') &&
    settings.includes('v-for="preset in loadingMotionPresets"') &&
    settings.includes("key: 'bar'") &&
    settings.includes("key: 'pulse'") &&
    settings.includes("key: 'skeleton'") &&
    settings.includes("key: 'square-5'") &&
    settings.includes("key: 'square-11'") &&
    settings.includes("key: 'square-12'") &&
    settings.includes("import SquareLoader from '@/components/SquareLoader.vue'") &&
    settings.includes('components: {\n    SquareLoader,') &&
    settings.includes('loader: true') &&
    settings.includes('v-model.number="loadingMotionDuration"') &&
    settings.includes("key: 'loadingMotionPreset'") &&
    settings.includes("key: 'loadingMotionDuration'") &&
    !settings.includes('loadingAnimationStyle') &&
    !settings.includes('loader-choice') &&
    !settings.includes('v-model="scrollLayerMotionEnabled"') &&
    !settings.includes('v-model.number="scrollLayerMotionThreshold"') &&
    !settings.includes('v-model.number="scrollLayerMotionDistance"'),
  'Settings must include a dedicated motion panel backed by updateSettings, with loading presets and duration controls instead of removed scroll motion controls'
);

assert(
  settings.includes("no-panel-motion") &&
    settings.includes(":class=\"{ 'no-panel-motion': !pageMotionEnabled }\""),
  'Settings panel motion must be disabled with the global page motion switch'
);

const request = fs.readFileSync(path.join(root, 'src', 'utils', 'request.js'), 'utf8');
const neteaseUrl = fs.readFileSync(
  path.join(root, 'src', 'api', 'neteaseUrl.js'),
  'utf8'
);
const router = fs.readFileSync(path.join(root, 'src', 'router', 'index.js'), 'utf8');

assert(
  request.includes('startGlobalLoading();') &&
    request.includes('endGlobalLoading();') &&
    neteaseUrl.includes('trackGlobalLoading(') &&
    router.includes('startGlobalLoading();') &&
    router.includes('router.afterEach') &&
    router.includes('router.onError'),
  'Network fetches, axios requests, and route changes must keep their paired lifecycle hooks even though the visual global loading indicator is removed'
);

console.log('Page motion settings check passed.');
