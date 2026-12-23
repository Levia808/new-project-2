const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const settings = read('src/views/settings.vue');
const coverRow = read('src/components/CoverRow.vue');
const initLocalStorage = read('src/store/initLocalStorage.js');
const motionPanelStart = settings.indexOf(
  "v-show=\"activeSettingsPanel === 'motion'\""
);
const playbackPanelStart = settings.indexOf(
  "v-show=\"activeSettingsPanel === 'playback'\""
);
const playlistHoverPanelStart = settings.indexOf('playlist-hover-mode-grid');

assert(
  initLocalStorage.includes("playlistCardHoverMode: 'flip'"),
  'settings defaults must keep the current flip playlist card mode'
);

assert(
  settings.includes('playlistCardHoverModes()') &&
    settings.includes('playlistCardHoverMode: {') &&
    settings.includes("key: 'playlistCardHoverMode'") &&
    settings.includes("key: 'overlay'") &&
    settings.includes('歌单封面悬停动效') &&
    settings.includes('文字直接叠加在封面上'),
  'motion settings must expose flip and overlay playlist card hover modes'
);

assert(
  motionPanelStart >= 0 &&
    playbackPanelStart > motionPanelStart &&
    playlistHoverPanelStart > motionPanelStart &&
    playlistHoverPanelStart < playbackPanelStart,
  'playlist card hover mode panel must be inside settings motion panel'
);

assert(
  coverRow.includes("...mapState(['settings'])") &&
    coverRow.includes('playlistCardHoverMode()') &&
    coverRow.includes("'playlist-card--flip'") &&
    coverRow.includes("'playlist-card--overlay'"),
  'CoverRow must derive playlist card hover classes from settings'
);

assert(
  coverRow.includes('.item.playlist-card--flip') &&
    coverRow.includes('transform: rotateX(-90deg);') &&
    coverRow.includes('&:hover .playlist-card__content') &&
    coverRow.includes('transform: rotateX(0deg);'),
  'flip mode must preserve the current flip reveal motion'
);

assert(
  coverRow.includes('.item.playlist-card--overlay') &&
    coverRow.includes('display: flex;') &&
    coverRow.includes('flex-direction: column;') &&
    coverRow.includes('transform: none;') &&
    coverRow.includes('&:hover .cover') &&
    coverRow.includes('transform: scale(1.05);'),
  'overlay mode must keep text over the cover and use hover scale without flipping'
);

console.log('Playlist card hover mode settings check passed.');
