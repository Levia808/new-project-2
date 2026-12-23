const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const packageJson = JSON.parse(read('package.json'));
const packageLock = JSON.parse(read('package-lock.json'));
const vueConfig = read('vue.config.js');
const background = read('src/background.js');
const player = read('src/utils/Player.js');
const state = read('src/store/state.js');
const tray = read('src/electron/tray.js');
const menu = read('src/electron/menu.js');
const mpris = read('src/electron/mpris.js');
const ipcMain = read('src/electron/ipcMain.js');
const services = read('src/electron/services.js');
const settings = read('src/views/settings.vue');
const indexHtml = read('index.html');
const englishLocale = read('src/locale/lang/en.js');
const chineseLocale = read('src/locale/lang/zh-CN.js');
const turkishLocale = read('src/locale/lang/tr.js');

assert(packageJson.name === 'aria', 'package name must be aria');
assert(packageLock.name === 'aria', 'package-lock root name must be aria');
assert(
  packageLock.packages[''].name === 'aria',
  'package-lock package name must be aria'
);
assert(
  packageJson.repository.url === 'https://github.com/Levia808/Aria.git',
  'package repository must point to Levia808/Aria'
);

assert(
  vueConfig.includes("name: 'Aria'") &&
    vueConfig.includes("title: 'Aria'") &&
    vueConfig.includes("productName: 'Aria'") &&
    vueConfig.includes("publisherName: 'Aria'") &&
    vueConfig.includes("owner: 'Levia808'") &&
    vueConfig.includes("repo: 'Aria'"),
  'Vue/Electron packaging metadata must use Aria'
);

assert(
  background.includes("app.setName('Aria');") &&
    background.includes("title: 'Aria'") &&
    background.includes('https://github.com/Levia808/Aria/releases'),
  'Electron windows and update link must use Aria'
);

assert(
  player.includes(" - Aria") &&
    player.includes(": 'Aria';") &&
    state.includes("title: 'Aria'"),
  'renderer and player title fallback must use Aria'
);

assert(
  tray.includes("tray.setToolTip('Aria')") &&
    menu.includes("label: 'Aria'") &&
    menu.includes('https://github.com/Levia808/Aria') &&
    mpris.includes("name: 'aria'") &&
    mpris.includes("identity: 'Aria'") &&
    ipcMain.includes("largeImageText: 'Aria'") &&
    services.includes("path.join(fallbackRoot, 'Aria', 'netease-url')"),
  'desktop integrations must expose Aria'
);

assert(
  settings.includes('管理 Aria 账号状态') &&
    settings.includes('Aria 账号状态') &&
    settings.includes('异常：Aria 本地缺少 MUSIC_U') &&
    settings.includes('Aria 账号异常：') &&
    settings.includes('登录状态正常：Aria 与 Netease URL 均可用'),
  'settings account status copy must use Aria'
);

assert(
  indexHtml.includes('<title>Aria</title>') &&
    indexHtml.includes('apple-mobile-web-app-title" content="Aria"') &&
    indexHtml.includes("We're sorry but Aria doesn't work properly"),
  'static index title copy must use Aria'
);

assert(
  englishLocale.includes('Aria promises not to save') &&
    englishLocale.includes('https://github.com/Levia808/Aria') &&
    chineseLocale.includes('Aria 承诺不会保存') &&
    chineseLocale.includes('https://github.com/Levia808/Aria') &&
    turkishLocale.includes('Aria hesab') &&
    turkishLocale.includes('https://github.com/Levia808/Aria'),
  'login notices must use Aria and the Aria repository'
);

console.log('Aria visible name check passed.');
