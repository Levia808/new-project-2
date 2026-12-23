import { app, dialog, globalShortcut, ipcMain } from 'electron';
import { registerGlobalShortcut } from '@/electron/globalShortcut';
import cloneDeep from 'lodash/cloneDeep';
import shortcuts from '@/utils/shortcuts';
import { createMenu } from './menu';
import { desktopSettings, guardIpc } from './ipcPolicy';
import { isCreateTray, isMac } from '@/utils/platform';

const clc = require('@/electron/safeCliColor');
const log = text => {
  console.log(`${clc.blueBright('[ipcMain.js]')} ${text}`);
};

const exitAsk = win => {
  dialog
    .showMessageBox({
      type: 'info',
      title: 'Information',
      cancelId: 2,
      defaultId: 0,
      message: '确定要关闭吗？',
      buttons: ['最小化', '直接退出'],
    })
    .then(result => {
      if (result.response == 0) {
        win.minimize(); //调用 最小化实例方法
      } else if (result.response == 1) {
        app.exit(0);
      }
    })
    .catch(err => {
      log(err);
    });
};

const exitAskWithoutMac = win => {
  dialog
    .showMessageBox({
      type: 'info',
      title: 'Information',
      cancelId: 2,
      defaultId: 0,
      message: '确定要关闭吗？',
      buttons: ['最小化到托盘', '直接退出'],
      checkboxLabel: '记住我的选择',
    })
    .then(result => {
      if (result.checkboxChecked && result.response !== 2) {
        win.webContents.send(
          'rememberCloseAppOption',
          result.response === 0 ? 'minimizeToTray' : 'exit'
        );
      }

      if (result.response === 0) {
        win.hide(); //调用 最小化实例方法
      } else if (result.response === 1) {
        app.exit(0);
      }
    })
    .catch(err => {
      log(err);
    });
};

const client = require('discord-rich-presence')('818936529484906596');
client.on('error', () => log('Discord presence unavailable'));

/**
 * Make data a Buffer.
 *
 * @param {?} data The data to convert.
 * @returns {import("buffer").Buffer} The converted data.
 */
function toBuffer(data) {
  if (data instanceof Buffer) {
    return data;
  } else {
    return Buffer.from(data);
  }
}

/**
 * Get the file base64 data from bilivideo.
 *
 * @param {string} url The URL to fetch.
 * @returns {Promise<string>} The file base64 data.
 */
async function getBiliVideoFile(url) {
  const axios = await import('axios').then(m => m.default);
  const response = await axios.get(url, {
    headers: {
      Referer: 'https://www.bilibili.com/',
      'User-Agent': 'okhttp/3.4.1',
    },
    responseType: 'arraybuffer',
  });

  const buffer = toBuffer(response.data);
  const encodedData = buffer.toString('base64');

  return encodedData;
}

/**
 * Parse the source string (`a, b`) to source list `['a', 'b']`.
 *
 * @param {import("@unblockneteasemusic/rust-napi").Executor} executor
 * @param {string} sourceString The source string.
 * @returns {string[]} The source list.
 */
function parseSourceStringToList(executor, sourceString) {
  const availableSource = executor.list();

  return sourceString
    .split(',')
    .map(s => s.trim().toLowerCase())
    .filter(source => availableSource.includes(source));
}

export function initIpcMain(win, store, trayEventEmitter, origin) {
  const bridge = guardIpc(ipcMain, win, origin);
  let unmExecutor;

  bridge.handle(
    'unblock-music',
    /**
     *
     * @param {*} _
     * @param {string | null} sourceListString
     * @param {Record<string, any>} ncmTrack
     * @param {UNM.Context} context
     */
    async (_, sourceListString, ncmTrack, options) => {
      // Do not accept executable paths or arbitrary provider configuration from a page.
      const context = {
        enableFlac: options.enableFlac,
        proxyUri: options.proxyUri ?? null,
        searchMode: options.searchMode,
        config: {
          'joox:cookie': options.config?.['joox:cookie'] ?? null,
          'qq:cookie': options.config?.['qq:cookie'] ?? null,
        },
      };
      // Formt the track input
      // FIXME: Figure out the structure of Track
      const song = {
        id: ncmTrack.id && ncmTrack.id.toString(),
        name: ncmTrack.name,
        duration: ncmTrack.dt,
        album: ncmTrack.al && {
          id: ncmTrack.al.id && ncmTrack.al.id.toString(),
          name: ncmTrack.al.name,
        },
        artists: ncmTrack.ar
          ? ncmTrack.ar.map(({ id, name }) => ({
              id: id && id.toString(),
              name,
            }))
          : [],
      };

      try {
        // An optional native provider must not prevent the window from opening.
        if (!unmExecutor) {
          const { Executor } = require('@unblockneteasemusic/rust-napi');
          unmExecutor = new Executor();
        }
        const sourceList = typeof sourceListString === 'string'
          ? parseSourceStringToList(unmExecutor, sourceListString)
          : ['ytdl', 'bilibili', 'pyncm', 'kugou'];
        // TODO: tell users to install yt-dlp.
        const matchedAudio = await unmExecutor.search(
          sourceList,
          song,
          context
        );
        const retrievedSong = await unmExecutor.retrieve(matchedAudio, context);

        // bilibili's audio file needs some special treatment
        if (retrievedSong.url.includes('bilivideo.com')) {
          retrievedSong.url = await getBiliVideoFile(retrievedSong.url);
        }

        log(`respond with retrieve song…`);
        return retrievedSong;
      } catch (err) {
        log(`Alternate audio provider failed: ${err?.name || 'Error'}`);
        return null;
      }
    }
  );

  bridge.on('close', () => {
    if (isMac) {
      win.hide();
      exitAsk(win);
    } else {
      let closeOpt = store.get('settings.closeAppOption');
      if (closeOpt === 'exit') {
        app.exit(0);
      } else if (closeOpt === 'minimizeToTray') {
        win.hide();
      } else {
        exitAskWithoutMac(win);
      }
    }
  });

  bridge.on('minimize', () => {
    win.minimize();
  });

  bridge.on('maximizeOrUnmaximize', () => {
    win.isMaximized() ? win.unmaximize() : win.maximize();
  });

  bridge.on('settings', (event, options) => {
    const settings = desktopSettings(options);
    const previous = store.get('settings.enableGlobalShortcut');
    for (const [key, value] of Object.entries(settings)) store.set(`settings.${key}`, value);
    if (settings.enableGlobalShortcut !== undefined && settings.enableGlobalShortcut !== previous) {
      globalShortcut.unregisterAll();
      if (settings.enableGlobalShortcut) registerGlobalShortcut(win, store);
    }
  });

  bridge.on('playDiscordPresence', (event, track) => {
    client.updatePresence({
      details: track.name + ' - ' + track.ar.map(ar => ar.name).join(','),
      state: track.al.name,
      endTimestamp: Date.now() + track.dt,
      largeImageKey: track.al.picUrl,
      largeImageText: 'Listening ' + track.name,
      smallImageKey: 'play',
      smallImageText: 'Playing',
      instance: true,
    });
  });

  bridge.on('pauseDiscordPresence', (event, track) => {
    client.updatePresence({
      details: track.name + ' - ' + track.ar.map(ar => ar.name).join(','),
      state: track.al.name,
      largeImageKey: track.al.picUrl,
      largeImageText: 'Aria',
      smallImageKey: 'pause',
      smallImageText: 'Pause',
      instance: true,
    });
  });

  const setProxy = proxyRules => win.webContents.session.setProxy(proxyRules ? { proxyRules } : {})
    .then(() => store.set('proxy', proxyRules))
    .catch(error => log(`Proxy change failed: ${error.name}`));
  bridge.on('setProxy', (_, config) => setProxy(`${config.protocol}://${config.server}:${config.port}`));
  bridge.on('removeProxy', () => setProxy(''));

  bridge.on('switchGlobalShortcutStatusTemporary', (e, status) => {
    log('switchGlobalShortcutStatusTemporary');
    if (status === 'disable') {
      globalShortcut.unregisterAll();
    } else if (store.get('settings.enableGlobalShortcut') !== false) {
      registerGlobalShortcut(win, store);
    }
  });

  bridge.on('updateShortcut', (e, { id, type, shortcut }) => {
    log('updateShortcut');
    const current = store.get('settings.shortcuts', cloneDeep(shortcuts));
    const target = current.find(item => item.id === id);
    if (!target) return;
    target[type] = shortcut;
    store.set('settings.shortcuts', current);

    createMenu(win, store);
    globalShortcut.unregisterAll();
    if (store.get('settings.enableGlobalShortcut') !== false) registerGlobalShortcut(win, store);
  });

  bridge.on('restoreDefaultShortcuts', () => {
    log('restoreDefaultShortcuts');
    store.set('settings.shortcuts', cloneDeep(shortcuts));

    createMenu(win, store);
    globalShortcut.unregisterAll();
    if (store.get('settings.enableGlobalShortcut') !== false) registerGlobalShortcut(win, store);
  });

  bridge.handle('aria-show-warning', (_, message) =>
    dialog.showMessageBox(win, { type: 'warning', message }).then(() => undefined)
  );

  bridge.handle('select-download-directory', async () => {
    const result = await dialog.showOpenDialog(win, {
      title: '选择下载目录',
      properties: ['openDirectory', 'createDirectory'],
    });
    if (result.canceled || !result.filePaths.length) return '';
    return result.filePaths[0];
  });

  if (isCreateTray) {
    bridge.on('updateTrayTooltip', (_, title) => {
      trayEventEmitter.emit('updateTooltip', title);
    });
    bridge.on('updateTrayPlayState', (_, isPlaying) => {
      trayEventEmitter.emit('updatePlayState', isPlaying);
    });
    bridge.on('updateTrayLikeState', (_, isLiked) => {
      trayEventEmitter.emit('updateLikeState', isLiked);
    });
    bridge.on('updateTrayIcon', () => {
      trayEventEmitter.emit('updateIcon');
    });
  }
}
