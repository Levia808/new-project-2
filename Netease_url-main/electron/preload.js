const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('neteaseDesktop', {
  platform: process.platform,
  isDesktop: true,
  showItemInFolder: (filePath) => ipcRenderer.invoke('show-item-in-folder', filePath),
  neteaseWebLogin: (options) => ipcRenderer.invoke('netease-web-login', options || {}),
  minimizeWindow: () => ipcRenderer.invoke('window-minimize'),
  toggleFullscreen: () => ipcRenderer.invoke('window-toggle-fullscreen'),
  isFullscreen: () => ipcRenderer.invoke('window-is-fullscreen'),
  closeToTray: () => ipcRenderer.invoke('window-close-to-tray'),
  beginWindowDrag: (point) => ipcRenderer.invoke('window-drag-begin', point || {}),
  moveWindowDrag: (point) => ipcRenderer.invoke('window-drag-move', point || {}),
  endWindowDrag: () => ipcRenderer.invoke('window-drag-end'),
  debugWindowControl: (payload) => ipcRenderer.invoke('window-control-debug', payload || {}),
  onFullscreenChanged: (callback) => {
    if (typeof callback !== 'function') {
      return () => {};
    }
    const listener = (_event, fullscreen) => callback(Boolean(fullscreen));
    ipcRenderer.on('window-fullscreen-changed', listener);
    return () => ipcRenderer.removeListener('window-fullscreen-changed', listener);
  },
});
