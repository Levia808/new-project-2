const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(
  path.join(root, 'src', 'views', 'settings.vue'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function assertContains(text, message) {
  assert(source.includes(text), message);
}

function assertMatches(pattern, message) {
  assert(pattern.test(source), message);
}

for (const panel of [
  'account',
  'general',
  'downloads',
  'playback',
  'system',
  'network',
]) {
  assertContains(`key: '${panel}'`, `settings menu missing ${panel} entry`);
}

assertContains(
  "activeSettingsPanel: 'menu'",
  'settings must open on the category menu'
);
assertContains(
  "openSettingsPanel(panel)",
  'settings must switch category pages through a real method'
);
assertContains(
  `v-for="panel in settingsPanels"`,
  'settings menu must be generated from the panel contract'
);
assertContains(
  `@click.stop="openSettingsPanel(panel.key)"`,
  'settings menu cards must open detail pages only after click'
);

for (const realBinding of [
  'v-model="lang"',
  'v-model="appearance"',
  'v-model="themeColor"',
  'v-model="musicQuality"',
  'v-model="neteaseUrlServiceBaseUrl"',
  'v-model="neteaseUrlCookieInput"',
  '@click="saveNeteaseUrlCookie"',
  '@click="createNeteaseUrlQrLogin(false)"',
  '@click="startNeteaseUrlBrowserLogin"',
  '@click="refreshNeteaseUrlDownloadHistory"',
  'v-for="task in neteaseUrlDownloadHistory"',
  'v-model="automaticallyCacheSongs"',
  'v-model="cacheLimit"',
  '@click="clearCache()"',
  'v-model="showLyricsTranslation"',
  'v-model="lyricsBackground"',
  'v-model="enableUnblockNeteaseMusic"',
  'v-model="unmSource"',
  '@click="lastfmConnect()"',
  'v-model="closeAppOption"',
  'v-model="proxyProtocol"',
  '@click="sendProxyConfig"',
  'v-model="enableGlobalShortcut"',
  '@click.stop="readyToRecordShortcut(shortcut.id, \'shortcut\')"',
]) {
  assertContains(realBinding, `real setting binding missing: ${realBinding}`);
}

assertMatches(
  /@click="[\s\S]*?controlNeteaseUrlDownloadTask\(\s*task,\s*task\.primary_action\.action\s*\)[\s\S]*?"/,
  'download history primary action must remain wired to backend task control'
);

assert(
  !source.includes('data-open-view='),
  'static prototype data-open-view controls must not be used in the live Vue view'
);

console.log('Settings second-level menu contract check passed.');
