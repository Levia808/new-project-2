const { contextBridge, ipcRenderer } = require('electron');

const sends = {
  uiMounted: 'aria-ui-mounted', close: 'close', minimize: 'minimize',
  toggleMaximize: 'maximizeOrUnmaximize', saveDesktopSettings: 'settings',
  updateTrayTooltip: 'updateTrayTooltip', updateTrayPlayState: 'updateTrayPlayState',
  updateTrayLikeState: 'updateTrayLikeState', updateTrayIcon: 'updateTrayIcon',
  updatePosition: 'playerCurrentTrackTime', publishSeek: 'seeked',
  publishMetadata: 'metadata', publishPlayback: 'player',
  publishRepeat: 'switchRepeatMode', publishShuffle: 'switchShuffle',
  playDiscordPresence: 'playDiscordPresence', pauseDiscordPresence: 'pauseDiscordPresence',
  setProxy: 'setProxy', removeProxy: 'removeProxy',
  temporarilySetShortcuts: 'switchGlobalShortcutStatusTemporary',
  updateShortcut: 'updateShortcut', restoreDefaultShortcuts: 'restoreDefaultShortcuts',
};
const requests = {
  selectDownloadDirectory: 'select-download-directory',
  showWarning: 'aria-show-warning',
  saveOsdLyrics: 'save-osd-lyrics',
  resolveAlternateAudio: 'unblock-music',
};
const events = {
  onMaximized: 'isMaximized', onChangeRoute: 'changeRouteTo', onLastfmToken: 'lastfm-token',
  onSearch: 'search', onPlayPause: 'play', onNext: 'next', onPrevious: 'previous',
  onIncreaseVolume: 'increaseVolume', onDecreaseVolume: 'decreaseVolume',
  onLike: 'like', onRepeat: 'repeat', onShuffle: 'shuffle', onRouterGo: 'routerGo',
  onNextUp: 'nextUp', onRememberCloseOption: 'rememberCloseAppOption', onSetPosition: 'setPosition',
};

if (process.isMainFrame) {
  const bridge = { platform: process.platform };
  for (const [method, channel] of Object.entries(sends)) {
    bridge[method] = (...args) => ipcRenderer.send(channel, ...args);
  }
  for (const [method, channel] of Object.entries(requests)) {
    bridge[method] = (...args) => ipcRenderer.invoke(channel, ...args);
  }
  for (const [method, channel] of Object.entries(events)) {
    bridge[method] = listener => {
      if (typeof listener !== 'function') throw new TypeError('Expected a listener');
      const notify = (_, ...args) => listener(...args);
      ipcRenderer.on(channel, notify);
      return () => ipcRenderer.removeListener(channel, notify);
    };
  }
  contextBridge.exposeInMainWorld('ariaDesktop', bridge);
}
