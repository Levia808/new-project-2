const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const requestLayer = read('src/utils/request.js');
const trackApi = read('src/api/track.js');

for (const basePath of [
  '/search',
  '/cloudsearch',
  '/playlist/detail',
  '/playlist/track/all',
  '/album/detail',
  '/album/songs',
  '/song/detail',
  '/song/url',
  '/song/url/v1',
  '/toplist/detail',
]) {
  assert(
    !requestLayer.includes(`  '${basePath}',`),
    `YesPlayMusic base API ${basePath} must not be routed through Netease URL bridge`
  );
}

for (const accountPath of [
  '/user/account',
  '/user/playlist',
  '/user/record',
  '/likelist',
  '/album/sublist',
  '/artist/sublist',
  '/mv/sublist',
]) {
  assert(
    requestLayer.includes(`  '${accountPath}',`),
    `migrated account API ${accountPath} should remain bridge-compatible`
  );
}

assert(
  requestLayer.includes('config.__skipNeteaseUrlBridge !== true'),
  'request layer must allow critical native calls to opt out of the bridge'
);
assert(
  trackApi.includes("import { isNeteaseUrlLoggedIn } from '@/utils/auth';"),
  'track API must detect whether the migrated parser is configured'
);
assert(
  trackApi.includes("url: '/song/url'") &&
    trackApi.includes('__skipNeteaseUrlBridge: true'),
  'native song URL fallback must bypass the Netease URL bridge'
);
assert(
  trackApi.includes('if (!isNeteaseUrlLoggedIn())') &&
    trackApi.includes('return fetchNativeSongUrl();'),
  'unmigrated YesPlayMusic playback must use the native API first'
);
assert(
  trackApi.includes('Netease URL parse failed, falling back to native /song/url') &&
    trackApi.includes('.catch(error =>'),
  'migrated parser failures must fall back to the native YesPlayMusic playback chain'
);

console.log('YesPlayMusic basics-first integration check passed.');
