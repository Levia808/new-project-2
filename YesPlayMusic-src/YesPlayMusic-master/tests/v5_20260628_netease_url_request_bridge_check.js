const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assertContains(file, text, label) {
  const content = read(file);
  if (!content.includes(text)) {
    throw new Error(`${label} missing in ${file}: ${text}`);
  }
}

function assertLoginModeHydration(file, label) {
  const content = read(file);
  if (
    !/this\.\$store\.commit\('updateData',\s*\{\s*key:\s*'loginMode',\s*value:\s*'account',?\s*\}\);/m.test(
      content
    )
  ) {
    throw new Error(`${label} missing in ${file}`);
  }
}

assertContains(
  'src/utils/request.js',
  "import { getCookie, isNeteaseUrlLoggedIn } from '@/utils/auth';",
  'request layer must be able to detect migrated login state'
);
if (read('src/utils/request.js').includes('doLogout')) {
  throw new Error('request layer must not clear login state on global API 301');
}
assertContains(
  'src/utils/request.js',
  'function getNeteaseUrlBaseURL()',
  'request layer must read the configured Netease URL backend'
);
assertContains(
  'src/utils/request.js',
  'readSettings().neteaseUrlServiceBaseUrl',
  'request layer must respect settings.neteaseUrlServiceBaseUrl'
);
assertContains(
  'src/utils/request.js',
  'const NETEASE_URL_COMPATIBLE_PATHS = new Set([',
  'request layer must keep bridge routing scoped to compatible paths'
);
assertContains(
  'src/utils/request.js',
  "  '/user/account',",
  'request bridge must support account profile endpoint'
);
assertContains(
  'src/utils/request.js',
  "  '/likelist',",
  'request bridge must support liked song endpoint'
);
assertContains(
  'src/utils/request.js',
  "  '/user/record',",
  'request bridge must support user play history endpoint'
);
assertContains(
  'src/utils/request.js',
  'NETEASE_URL_COMPATIBLE_PATHS.has(path)',
  'request bridge must avoid routing unknown YesPlayMusic APIs'
);
for (const basePath of [
  "  '/search',",
  "  '/playlist/detail',",
  "  '/album/detail',",
  "  '/song/detail',",
  "  '/song/url',",
]) {
  if (read('src/utils/request.js').includes(basePath)) {
    throw new Error(
      `request bridge must not capture YesPlayMusic base API path: ${basePath}`
    );
  }
}
assertContains(
  'src/utils/request.js',
  "isNeteaseUrlLoggedIn() &&\n    getCookie('MUSIC_U') === undefined",
  'request layer must use backend bridge only when official cookie is absent'
);
assertContains(
  'src/utils/request.js',
  'function getMusicUCookieParam()',
  'request layer must normalize the local MUSIC_U cookie for API calls'
);
assertContains(
  'src/utils/request.js',
  "if (baseURL[0] !== '/' && musicUCookie)",
  'Electron and web requests to the YesPlayMusic API must both carry MUSIC_U'
);
const requestSource = read('src/utils/request.js');
const cookieParamStart = requestSource.indexOf('const musicUCookie');
const cookieParamEnd = requestSource.indexOf(
  'if (!process.env.IS_ELECTRON',
  cookieParamStart
);
const cookieParamBlock = requestSource.slice(cookieParamStart, cookieParamEnd);
if (cookieParamBlock.includes('!process.env.IS_ELECTRON')) {
  throw new Error(
    'request layer must not withhold the local MUSIC_U cookie from Electron account APIs'
  );
}
assertContains(
  'src/utils/request.js',
  'config.__skipNeteaseUrlBridge !== true',
  'request layer must let native playback opt out of backend bridge'
);
assertContains(
  'src/api/user.js',
  "const uid = typeof params === 'object' ? params.uid : params;",
  'liked songs API must accept the object shape used by store actions'
);
assertContains(
  'src/views/settings.vue',
  "this.$store.commit('updateData', { key: 'user', value: profile });",
  'settings login must hydrate YesPlayMusic user state'
);
assertLoginModeHydration(
  'src/views/settings.vue',
  'settings login must hydrate YesPlayMusic login mode'
);

console.log('Netease URL request bridge check passed.');
