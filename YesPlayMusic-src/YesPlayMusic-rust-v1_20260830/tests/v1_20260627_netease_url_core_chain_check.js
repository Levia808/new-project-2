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

assertContains(
  'src/api/neteaseUrl.js',
  "const DEFAULT_BASE_URL = 'http://127.0.0.1:51230'",
  'default backend service URL'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/song/url/v1'",
  'song parse endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/download-task'",
  'download task endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'showDownloadTaskFile',
  'download task file reveal endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'getBackendHealth',
  'backend health endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'retryDownloadTask',
  'download task retry endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'pauseDownloadTask',
  'download task pause endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'resumeDownloadTask',
  'download task resume endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/member-cookie'",
  'member cookie endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/qr-login/create'",
  'Netease URL QR login create endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/qr-login/status'",
  'Netease URL QR login status endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/member-cookie/browser-login'",
  'Netease URL browser login endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'requestJson(`/api/login/status',
  'Netease URL login status endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  "requestJson('/api/member-cookie', {\n    method: 'DELETE'",
  'Netease URL clear member cookie endpoint'
);
assertContains(
  'src/api/neteaseUrl.js',
  'normalizeMemberCookie(cookie)',
  'raw MUSIC_U normalization before saving cookie'
);
assertContains(
  'src/api/track.js',
  "import { resolveSongUrl, normalizeNeteaseUrlQuality } from '@/api/neteaseUrl'",
  'YesPlayMusic track API adapter import'
);
assertContains(
  'src/api/track.js',
  'if (!isNeteaseUrlLoggedIn())',
  'getMP3 keeps native YesPlayMusic playback when migrated login is not configured'
);
assertContains(
  'src/api/track.js',
  'Netease URL parse failed, falling back to native /song/url',
  'getMP3 falls back to native playback when backend parsing fails'
);
assertContains(
  'src/utils/Player.js',
  'Netease URL 解析失败:',
  'player exposes backend parse failures'
);
assertContains(
  'src/utils/Player.js',
  'return source ?? this._getAudioSourceFromUnblockMusic(track)',
  'player keeps existing fallback path'
);
assertContains(
  'src/utils/Player.js',
  'https://music.163.com/song/media/outer/url?id=',
  'player keeps NetEase outer URL fallback'
);
assertContains(
  'src/components/TrackList.vue',
  '@click="downloadTrack"',
  'track context menu download action'
);
assertContains(
  'src/components/TrackList.vue',
  'createDownloadTask(trackID, quality)',
  'download action queues backend download task'
);
assertContains(
  'src/views/settings.vue',
  'neteaseUrlServiceBaseUrl',
  'settings service section'
);
assertContains(
  'src/views/settings.vue',
  'saveMemberCookie(cookie',
  'settings saves backend member cookie'
);
assertContains(
  'src/views/settings.vue',
  'createNeteaseUrlQrLogin',
  'settings exposes Netease URL QR login'
);
assertContains(
  'src/views/settings.vue',
  'startNeteaseUrlBrowserLogin',
  'settings exposes Netease URL browser login'
);
assertContains(
  'src/views/settings.vue',
  'clearNeteaseUrlLogin',
  'settings can clear migrated login state'
);
assertContains(
  'src/views/settings.vue',
  'refreshNeteaseUrlLoginStatus(false)',
  'settings checks migrated login state on entry'
);
assertContains(
  'src/views/settings.vue',
  'setNeteaseUrlLoginState(profile)',
  'settings syncs migrated login state into YesPlayMusic shell'
);
assertContains(
  'src/views/settings.vue',
  'clearNeteaseUrlLoginState()',
  'settings clears migrated login bridge state'
);
assertContains(
  'src/views/settings.vue',
  'neteaseUrlDownloadHistory',
  'settings exposes download/decode task panel'
);
assertContains(
  'src/utils/auth.js',
  'isNeteaseUrlLoggedIn',
  'auth can detect migrated Netease URL login state'
);
assertContains(
  'src/utils/auth.js',
  'isAccountLoggedIn() || isUsernameLoggedIn() || isNeteaseUrlLoggedIn()',
  'loose login accepts migrated Netease URL login state'
);
assertContains(
  'src/utils/request.js',
  'function shouldUseNeteaseUrlBridge(config)',
  'request bridge detects migrated Netease URL login without official cookie'
);
assertContains(
  'src/utils/request.js',
  'NETEASE_URL_COMPATIBLE_PATHS.has(path)',
  'request bridge only routes known compatible API paths'
);
assertContains(
  'src/utils/request.js',
  'config.__skipNeteaseUrlBridge !== true',
  'request bridge lets critical native YesPlayMusic API calls opt out'
);
assertContains(
  'src/components/Navbar.vue',
  'neteaseUrlLoginProfile',
  'navbar can read migrated Netease URL profile'
);
assertContains(
  'src/components/Navbar.vue',
  "to: '/downloads'",
  'navbar exposes the migrated download page'
);
assertContains(
  'src/router/index.js',
  "path: '/downloads'",
  'router exposes the migrated download page'
);
assertContains(
  'src/router/index.js',
  "component: () => import('@/views/downloads.vue')",
  'router loads the migrated download view'
);
assertContains(
  'src/views/downloads.vue',
  'getDownloadHistory',
  'download page exposes backend task history'
);
assertContains(
  'src/views/downloads.vue',
  'primaryAction(task)',
  'download page renders one backend-driven row action'
);
assertContains(
  'src/views/downloads.vue',
  'pauseDownloadTask',
  'download page can pause active backend download tasks'
);
assertContains(
  'src/views/downloads.vue',
  'resumeDownloadTask',
  'download page can resume paused backend download tasks'
);
assertContains(
  'src/views/downloads.vue',
  'retryDownloadTask',
  'download page can retry failed backend download tasks'
);
assertContains(
  'src/views/downloads.vue',
  'showDownloadTaskFile',
  'download page can open completed backend download files'
);
assertContains(
  'src/views/downloads.vue',
  'downloadHistoryError',
  'download page exposes download history failures instead of staying empty'
);
assertContains(
  'src/views/settings.vue',
  'refreshNeteaseUrlDownloadHistory',
  'settings can refresh download history'
);
assertContains(
  'src/views/settings.vue',
  'refreshNeteaseUrlBackendStatus',
  'settings can check backend health'
);
assertContains(
  'src/views/settings.vue',
  'result.ffmpeg?.message',
  'settings exposes ffmpeg metadata capability state'
);
assertContains(
  'src/views/settings.vue',
  'controlNeteaseUrlDownloadTask',
  'settings can control download tasks'
);
assertContains(
  'src/store/initLocalStorage.js',
  "neteaseUrlServiceBaseUrl: 'http://127.0.0.1:51230'",
  'default service URL in local settings'
);
assertContains(
  'src/electron/services.js',
  'export async function startNeteaseUrlBackend()',
  'Electron service can start Netease URL backend'
);
assertContains(
  'src/electron/services.js',
  'NETEASE_URL_BACKEND_DIR',
  'backend path can be configured without hard-coding only one workspace'
);
assertContains(
  'src/electron/services.js',
  'NETEASE_URL_PORT',
  'backend port can be configured'
);
assertContains(
  'src/electron/services.js',
  "BACKEND_DIR_NAME = 'Netease_url-main'",
  'backend lookup scans for Netease_url-main'
);
assertContains(
  'src/electron/services.js',
  "path.join(process.cwd(), 'build', 'netease-url-backend')",
  'backend lookup supports prepared dev resources'
);
assertContains(
  'src/background.js',
  'startNeteaseUrlBackend',
  'Electron startup invokes Netease URL backend launcher'
);
assertContains(
  'package.json',
  '"netease-url:prepare-backend": "node scripts/v1_20260627_prepare_netease_url_backend.js"',
  'package script prepares backend resources'
);
assertContains(
  'package.json',
  '"electron:build-win": "npm run netease-url:prepare-backend && vue-cli-service electron:build -p never -w"',
  'Windows Electron build prepares backend resources first'
);
assertContains(
  'vue.config.js',
  'extraResources',
  'electron builder includes extra backend resources'
);
assertContains(
  'vue.config.js',
  "to: 'Netease_url-main'",
  'backend is copied to packaged resources root'
);
assertContains(
  'scripts/v1_20260627_prepare_netease_url_backend.js',
  "const backendDirName = 'Netease_url-main'",
  'versioned backend packaging script'
);
assertContains(
  'scripts/v1_20260627_prepare_netease_url_backend.js',
  "path.join(sourceRoot, '.venv')",
  'backend packaging script copies Python runtime'
);

console.log('Netease URL core chain adapter check passed.');
