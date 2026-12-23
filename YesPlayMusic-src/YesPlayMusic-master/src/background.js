'use strict';
import path from 'path';
import { existsSync } from 'fs';
import {
  app,
  BrowserWindow,
  shell,
  dialog,
  globalShortcut,
  ipcMain,
  nativeTheme,
  screen,
} from 'electron';
import {
  isWindows,
  isMac,
  isLinux,
  isDevelopment,
  isCreateTray,
  isCreateMpris,
} from '@/utils/platform';
import { NETEASE_URL_PORT, configureNeteaseUrlPort, startNeteaseMusicApi, startNeteaseUrlBackend } from './electron/services';
import { initIpcMain } from './electron/ipcMain.js';
import { createMenu } from './electron/menu';
import { createTray } from '@/electron/tray';
import { createTouchBar } from './electron/touchBar';
import { createDockMenu } from './electron/dockMenu';
import { registerGlobalShortcut } from './electron/globalShortcut';
import { autoUpdater } from 'electron-updater';
import installExtension, { VUEJS_DEVTOOLS } from 'electron-devtools-installer';
import { EventEmitter } from 'events';
import express from 'express';
import expressProxy from 'express-http-proxy';
import Store from 'electron-store';
import { createMpris, createDbus } from '@/electron/mpris';
import { webUrl, isLastfm, lastfmCallbackToken } from './electron/navigation';
import { isAppRenderer } from './electron/ipcPolicy';
import { spawn } from 'child_process';
import { configureQaIsolation } from './electron/qaIsolation.cjs';
const clc = require('@/electron/safeCliColor');
const qaIsolation = configureQaIsolation(app, process.env);
if (qaIsolation.enabled) configureNeteaseUrlPort(qaIsolation.pythonPort);
const { AUTH_HEADER, GATEWAY, createToken, requestStatus, isProtectedPath, readBackendPath } = require('./electron/localApiTrust');
const uiOrigin = new URL(process.env.WEBPACK_DEV_SERVER_URL || GATEWAY).origin;

const log = text => {
  console.log(`${clc.blueBright('[background.js]')} ${text}`);
};

app.setName('Aria');

const closeOnLinux = (e, win, store) => {
  let closeOpt = store.get('settings.closeAppOption');
  if (closeOpt !== 'exit') {
    e.preventDefault();
  }

  if (closeOpt === 'ask') {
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
          win = null;
          app.exit(); //exit()直接关闭客户端，不会执行quit();
        }
      })
      .catch(err => {
        log(err);
      });
  } else if (closeOpt === 'exit') {
    win = null;
    app.quit();
  } else {
    win.hide();
  }
};

class Background {
  constructor() {
    this.window = null;
    this.ypmTrayImpl = null;
    this.store = new Store({
      windowWidth: {
        width: { type: 'number', default: 1440 },
        height: { type: 'number', default: 840 },
      },
    });
    this.gatewayToken = createToken();
    this.nodeToken = createToken();
    this.pythonToken = createToken();
    this.neteaseMusicAPI = null;
    this.neteaseUrlBackend = null;
    this.serviceReadiness = { node: 'starting', python: 'starting' };
    this.stopping = false;
    this.expressApp = null;
    this.willQuitApp = !isMac;

    this.init();
  }

  init() {
    log('initializing');

    // Make sure the app is singleton.
    if (!app.requestSingleInstanceLock()) return app.quit();

    // start netease music api
    this.nodeReady = startNeteaseMusicApi(this.nodeToken)
      .then(listener => {
        if (this.stopping) {
          listener.close();
          return false;
        }
        this.neteaseMusicAPI = listener;
        this.markReadiness('node', 'ready');
        return true;
      })
      .catch(error => {
        log(`Node API startup failed: ${error.code || error.name}`);
        this.markReadiness('node', 'unavailable');
        return false;
      });

    // create Express app
    this.createExpressApp();

    // handle app events
    this.handleAppEvents();

    // disable chromium mpris
    if (isCreateMpris) {
      app.commandLine.appendSwitch(
        'disable-features',
        'HardwareMediaKeyHandling,MediaSessionService'
      );
    }
  }

  markReadiness(service, state) {
    if (this.stopping || this.serviceReadiness[service] === state) return;
    this.serviceReadiness[service] = state;
    log(`startup ${service}-${state}: ${Math.round(process.uptime() * 1000)}ms`);
  }

  async initDevtools() {
    // Install Vue Devtools extension
    try {
      await installExtension(VUEJS_DEVTOOLS);
    } catch (e) {
      console.error('Vue Devtools failed to install:', e.toString());
    }

    // Exit cleanly on request from parent process in development mode.
    if (isWindows) {
      process.on('message', data => {
        if (data === 'graceful-exit') {
          app.quit();
        }
      });
    } else {
      process.on('SIGTERM', () => {
        app.quit();
      });
    }
  }

  createExpressApp() {
    log('creating express app');

    const expressApp = express();
    expressApp.disable('x-powered-by');
    expressApp.use((req, res, next) => {
      if (!['localhost:27232', '127.0.0.1:27232'].includes(req.headers.host)) return res.sendStatus(400);
      res.setHeader('X-Content-Type-Options', 'nosniff');
      if (!isProtectedPath(req.path)) return next();
      // The Vue dev server has its own origin; production requests are same-origin.
      const origin = req.headers.origin;
      if (process.env.WEBPACK_DEV_SERVER_URL && origin === uiOrigin) {
        res.setHeader('Access-Control-Allow-Origin', uiOrigin);
        res.setHeader('Access-Control-Allow-Credentials', 'true');
        res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-Netease-Cookie, X-Music-Cookie, X-Member-Cookie');
        res.setHeader('Access-Control-Allow-Methods', 'GET, POST, DELETE, PUT, PATCH');
        res.setHeader('Access-Control-Expose-Headers', 'X-YesPlay-Cookie');
        if (req.method === 'OPTIONS') return res.sendStatus(204);
      }
      const status = requestStatus(req, this.gatewayToken, { host: new URL(GATEWAY).host, origin: uiOrigin, streamed: true });
      if (status) return res.sendStatus(status);
      res.setHeader('Cache-Control', 'no-store');
      return next();
    });
    // Keep the existing origin (IndexedDB/localStorage), but serve only renderer assets there.
    expressApp.get(['/', '/index.html'], (_, res) => {
      res.setHeader('Content-Security-Policy', [
        "script-src 'self'", "style-src 'self' 'unsafe-inline'", "font-src 'self' data:",
        "img-src 'self' https: http: data: blob:", "media-src 'self' https: http: data: blob:",
        // node-vibrant bundles the legacy/FM palette worker as a same-origin Blob.
        "worker-src 'self' blob:",
        "object-src 'none'", "frame-src 'none'", "frame-ancestors 'none'", "base-uri 'none'",
        "form-action 'self'",
      ].join('; '));
      res.sendFile(path.join(__dirname, 'index.html'));
    });
    for (const directory of ['js', 'css', 'img', 'fonts', 'media']) {
      expressApp.use(`/${directory}`, express.static(path.join(__dirname, directory), { index: false }));
    }
    expressApp.get(['/favicon.ico', '/manifest.json'], (req, res) => res.sendFile(path.join(__dirname, req.path.slice(1))));
    const toService = (target, token, timeout) => expressProxy(target, {
      limit: '1mb', timeout,
      proxyReqOptDecorator(options) {
        // Do not forward the renderer credential or any cross-origin headers.
        options.headers[AUTH_HEADER] = token;
        delete options.headers.origin;
        delete options.headers['sec-fetch-site'];
        return options;
      },
      userResHeaderDecorator(headers) {
        for (const name of Object.keys(headers)) {
          if (name.startsWith('access-control-') || name === 'location') delete headers[name];
        }
        return headers;
      },
    });
    const apiProxy = toService(() => `http://127.0.0.1:${this.neteaseMusicAPI.address().port}`, this.nodeToken, 15000);
    const backendProxy = toService(`http://127.0.0.1:${NETEASE_URL_PORT}`, this.pythonToken, 640000);
    expressApp.use('/backend', (req, res, next) => {
      if (!readBackendPath(req.method, req.path)) return res.sendStatus(404);
      if (this.serviceReadiness.python !== 'ready') return res.status(503).json({ code: 503, message: 'Backend unavailable' });
      return backendProxy(req, res, next);
    });
    expressApp.use('/api', (req, res, next) => {
      this.nodeReady.then(ready => {
        if (res.destroyed || res.writableEnded) return;
        if (!ready) return res.status(503).json({ code: 503, message: 'Music API unavailable' });
        apiProxy(req, res, next);
      }).catch(next);
    });
    expressApp.get('/player', (req, res, next) => {
      if (!this.window || this.window.isDestroyed()) return res.sendStatus(503);
      this.window.webContents
        .executeJavaScript('window.yesplaymusic.player')
        .then(result => {
          res.send({
            currentTrack: result._isPersonalFM
              ? result._personalFMTrack
              : result._currentTrack,
            progress: result._progress,
          });
        }).catch(next);
    });
    expressApp.use((error, req, res, next) => {
      if (res.headersSent) return next(error);
      const status = error.status === 413 ? 413 : 502;
      return res.status(status).json({ code: status, message: 'Local service request failed' });
    });
    this.expressApp = expressApp.listen(27232, '127.0.0.1');
    this.uiServerReady = new Promise(resolve => {
      this.expressApp.once('listening', () => resolve(true));
      this.expressApp.once('error', error => {
        log(`Local UI host failed: ${error.code || error.name}`);
        resolve(false);
      });
    });
  }

  createWindow() {
    log('creating app window');

    const appearance = this.store.get('settings.appearance');
    const showLibraryDefault = this.store.get('settings.showLibraryDefault');

    const options = {
      width: this.store.get('window.width') || 1440,
      height: this.store.get('window.height') || 840,
      minWidth: 1080,
      minHeight: 720,
      titleBarStyle: isMac ? 'hiddenInset' : 'hidden',
      frame: !(
        isWindows ||
        (isLinux && this.store.get('settings.linuxEnableCustomTitlebar'))
      ),
      titleBarOverlay: false,
      title: 'Aria',
      show: false,
      icon: isWindows
        ? path.join(__static, 'img/icons/icon.ico')
        : path.join(__static, 'img/icons/128x128.png'),
      webPreferences: {
        webSecurity: true,
        nodeIntegration: false,
        contextIsolation: true,
        sandbox: true,
        preload: path.join(__dirname, 'preload.js'),
      },
      backgroundColor: '#222222',
    };

    if (this.store.get('window.x') && this.store.get('window.y')) {
      let x = this.store.get('window.x');
      let y = this.store.get('window.y');

      let displays = screen.getAllDisplays();
      let isResetWindiw = false;
      if (displays.length === 1) {
        let { bounds } = displays[0];
        if (
          x < bounds.x ||
          x > bounds.x + bounds.width - 50 ||
          y < bounds.y ||
          y > bounds.y + bounds.height - 50
        ) {
          isResetWindiw = true;
        }
      } else {
        isResetWindiw = true;
        for (let i = 0; i < displays.length; i++) {
          let { bounds } = displays[i];
          if (
            x > bounds.x &&
            x < bounds.x + bounds.width &&
            y > bounds.y &&
            y < bounds.y - bounds.height
          ) {
            // 检测到APP窗口当前处于一个可用的屏幕里，break
            isResetWindiw = false;
            break;
          }
        }
      }

      if (!isResetWindiw) {
        options.x = x;
        options.y = y;
      }
    }

    this.window = new BrowserWindow(options);
    initIpcMain(this.window, this.store, this.trayEventEmitter, uiOrigin);
    this.handleWindowEvents();
    const session = this.window.webContents.session;
    const contents = this.window.webContents;
    const isUiPage = value => {
      const url = webUrl(value);
      return url?.origin === uiOrigin && url.pathname === '/';
    };
    session.webRequest.onBeforeSendHeaders({ urls: [GATEWAY + '/*'] }, (details, callback) => {
      const headers = details.requestHeaders;
      for (const name of Object.keys(headers)) if (name.toLowerCase() === AUTH_HEADER) delete headers[name];
      const frame = details.frame;
      if (details.webContentsId === contents.id && frame && frame === contents.mainFrame &&
          isUiPage(frame.url) && isProtectedPath(new URL(details.url).pathname)) {
        headers[AUTH_HEADER] = this.gatewayToken;
      }
      callback({ requestHeaders: headers });
    });
    const allowPermission = (sender, permission, details) => sender === contents && details?.isMainFrame === true &&
      isUiPage(contents.getURL()) && ['fullscreen', 'speaker-selection'].includes(permission);
    session.setPermissionRequestHandler((sender, permission, callback, details) =>
      callback(allowPermission(sender, permission, details) && isUiPage(details.requestingUrl))
    );
    session.setPermissionCheckHandler((sender, permission, origin, details) =>
      allowPermission(sender, permission, details) && webUrl(origin)?.origin === uiOrigin
    );

    // hide menu bar on Microsoft Windows and Linux
    this.window.setMenuBarVisibility(false);
    this.window.webContents.session
      .clearStorageData({
        storages: ['serviceworkers', 'cachestorage'],
      })
      .catch(err => {
        log(`failed to clear renderer cache: ${err}`);
      });

    if (process.env.WEBPACK_DEV_SERVER_URL) {
      // Load the url of the dev server if in development mode
      this.window.loadURL(
        showLibraryDefault
          ? `${process.env.WEBPACK_DEV_SERVER_URL}/#/library`
          : process.env.WEBPACK_DEV_SERVER_URL
      );
      if (!process.env.IS_TEST) this.window.webContents.openDevTools();
    } else {
      this.window.loadURL(
        showLibraryDefault
          ? 'http://localhost:27232/#/library'
          : 'http://localhost:27232'
      );
    }
  }

  checkForUpdates() {
    if (isDevelopment) return;
    log('checkForUpdates');
    if (isLinux && process.env.APPIMAGE &&
        !existsSync(path.join(process.resourcesPath, 'app-update.yml'))) {
      log('Auto update unavailable: AppImage has no update configuration');
      return;
    }
    autoUpdater.checkForUpdatesAndNotify().catch(error => {
      log(`Update check failed: ${error?.name || 'unknown error'}`);
    });

    const showNewVersionMessage = info => {
      dialog
        .showMessageBox({
          title: '发现新版本 v' + info.version,
          message: '发现新版本 v' + info.version,
          detail: '是否前往 GitHub 下载新版本安装包？',
          buttons: ['下载', '取消'],
          type: 'question',
          noLink: true,
        })
        .then(result => {
          if (result.response === 0) {
            shell.openExternal(
              'https://github.com/Levia808/Aria/releases'
            );
          }
        });
    };

    autoUpdater.on('update-available', info => {
      showNewVersionMessage(info);
    });
  }

  handleWindowEvents() {
    this.window.once('ready-to-show', () => {
      log(`startup first-frame: ${Math.round(process.uptime() * 1000)}ms`);
      this.window.show();
      this.store.set('window', this.window.getBounds());
    });

    this.window.on('close', e => {
      log('window close event');

      if (isLinux) {
        closeOnLinux(e, this.window, this.store);
      } else if (isMac) {
        if (this.willQuitApp) {
          this.window = null;
          app.quit();
        } else {
          e.preventDefault();
          this.window.hide();
        }
      } else {
        let closeOpt = this.store.get('settings.closeAppOption');
        if (this.willQuitApp && (closeOpt === 'exit' || closeOpt === 'ask')) {
          this.window = null;
          app.quit();
        } else {
          e.preventDefault();
          this.window.hide();
        }
      }
    });

    this.window.on('resized', () => {
      this.store.set('window', this.window.getBounds());
    });

    this.window.on('moved', () => {
      this.store.set('window', this.window.getBounds());
    });

    this.window.on('maximize', () => {
      this.window.webContents.send('isMaximized', true);
    });

    this.window.on('unmaximize', () => {
      this.window.webContents.send('isMaximized', false);
    });

    const openExternal = url => {
      if (url) shell.openExternal(url.href).catch(error => log(`External link unavailable: ${error.name}`));
    };
    const restrictNavigation = (event, value) => {
      const url = webUrl(value);
      if (url && url.origin === uiOrigin && url.pathname === '/') return;
      event.preventDefault();
    };
    this.window.webContents.on('will-navigate', restrictNavigation);
    this.window.webContents.on('will-redirect', (event, target, _, mainFrame) => {
      if (mainFrame) restrictNavigation(event, target);
    });
    this.window.webContents.setWindowOpenHandler(({ url: target }) => {
      const url = webUrl(target);
      if (isLastfm(url) && url.pathname === '/api/auth/') {
        this.openLastfmLogin(url);
      } else if (url && url.origin !== uiOrigin) {
        openExternal(url);
      }
      return { action: 'deny' };
    });
  }

  openLastfmLogin(url) {
    if (this.lastfmWindow && !this.lastfmWindow.isDestroyed()) {
      this.lastfmWindow.focus();
      return;
    }
    const login = new BrowserWindow({
      parent: this.window,
      width: 800,
      height: 600,
      title: 'Last.fm',
      webPreferences: {
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        webSecurity: true,
        partition: 'lastfm-auth',
      },
    });
    this.lastfmWindow = login;
    login.once('closed', () => { this.lastfmWindow = null; });
    login.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    const restrictLogin = (event, target) => {
      const next = webUrl(target);
      if (isLastfm(next)) return;
      event.preventDefault();
      // Never give the remote window access to the local origin. Forward only the
      // expected callback, in the trusted application window's existing session.
      const token = lastfmCallbackToken(next, uiOrigin);
      if (!token) return;
      login.close();
      if (this.window && !this.window.isDestroyed()) this.window.webContents.send('lastfm-token', token);
    };
    login.webContents.on('will-navigate', restrictLogin);
    login.webContents.on('will-redirect', (event, target, _, mainFrame) => {
      if (mainFrame) restrictLogin(event, target);
    });
    login.loadURL(url.href).catch(error => {
      if (!login.isDestroyed()) {
        log(`Last.fm login unavailable: ${error.name}`);
        login.close();
      }
    });
  }

  handleAppEvents() {
    app.on('ready', async () => {
      // This method will be called when Electron has finished
      // initialization and is ready to create browser windows.
      // Some APIs can only be used after this event occurs.
      log('app ready event');

      // for development
      if (isDevelopment) {
        this.initDevtools();
      }

      if (!(await this.uiServerReady)) {
        dialog.showErrorBox('Aria', '无法启动本地界面服务，请关闭占用端口的程序后重试。');
        app.quit();
        return;
      }
      if (this.stopping) return;
      const markMounted = event => {
        if (!isAppRenderer(event, this.window, uiOrigin)) return;
        ipcMain.removeListener('aria-ui-mounted', markMounted);
        log(`startup ui-mounted: ${Math.round(process.uptime() * 1000)}ms`);
      };
      ipcMain.on('aria-ui-mounted', markMounted);
      log(`startup create-window: ${Math.round(process.uptime() * 1000)}ms`);
      if (isCreateTray) this.trayEventEmitter = new EventEmitter();
      this.createWindow();
      startNeteaseUrlBackend({
        token: this.pythonToken,
        isStopping: () => this.stopping,
        onChild: child => {
          this.neteaseUrlBackend = child;
          child.once('exit', () => {
            if (this.neteaseUrlBackend === child) this.neteaseUrlBackend = null;
            this.markReadiness('python', 'unavailable');
          });
        },
      }).then(ready => this.markReadiness('python', ready ? 'ready' : 'unavailable'))
        .catch(error => {
          log(`Python service startup failed: ${error.code || error.name}`);
          this.markReadiness('python', 'unavailable');
        });

      // create tray
      if (isCreateTray) {
        this.ypmTrayImpl = createTray(
          this.window,
          this.trayEventEmitter,
          this.store
        );
      }

      // set proxy
      const proxyRules = this.store.get('proxy');
      if (proxyRules) {
        this.window.webContents.session.setProxy({ proxyRules })
          .catch(error => log(`Saved proxy unavailable: ${error.name}`));
      }

      // check for updates
      this.checkForUpdates();

      // create menu
      createMenu(this.window, this.store);

      // create dock menu for macOS
      const createdDockMenu = createDockMenu(this.window);
      if (createDockMenu && app.dock) app.dock.setMenu(createdDockMenu);

      // create touch bar
      const createdTouchBar = createTouchBar(this.window, uiOrigin);
      if (createdTouchBar) this.window.setTouchBar(createdTouchBar);

      // register global shortcuts
      if (this.store.get('settings.enableGlobalShortcut') !== false) {
        registerGlobalShortcut(this.window, this.store);
      }

      // try to start osdlyrics process on start
      if (this.store.get('settings.enableOsdlyricsSupport')) {
        createDbus(this.window, uiOrigin).catch(error => {
          log(`OSDLyrics D-Bus unavailable: ${error.name}`);
        });
        log('try to start osdlyrics process');
        const osdlyricsProcess = spawn('osdlyrics');

        osdlyricsProcess.on('error', err => {
          log(`failed to start osdlyrics: ${err.message}`);
        });

        osdlyricsProcess.on('exit', (code, signal) => {
          log(`osdlyrics process exited with code ${code}, signal ${signal}`);
        });
      }

      // create mpris
      if (isCreateMpris) {
        createMpris(this.window, uiOrigin);
      }
    });

    app.on('activate', () => {
      // On macOS it's common to re-create a window in the app when the
      // dock icon is clicked and there are no other windows open.
      log('app activate event');
      if (this.window === null) {
        this.createWindow();
      } else {
        this.window.show();
      }
    });

    app.on('window-all-closed', () => {
      if (!isMac) {
        app.quit();
      }
    });

    app.on('before-quit', () => {
      this.willQuitApp = true;
    });

    const stopServices = () => {
      if (this.stopping) return;
      this.stopping = true;
      this.neteaseUrlBackend?.kill();
      this.neteaseMusicAPI?.close();
      this.expressApp?.close();
    };
    app.on('quit', stopServices);
    process.once('exit', stopServices);

    app.on('will-quit', () => {
      // unregister all global shortcuts
      globalShortcut.unregisterAll();
    });

    if (!isMac) {
      app.on('second-instance', (e, cl, wd) => {
        if (this.window) {
          this.window.show();
          if (this.window.isMinimized()) {
            this.window.restore();
          }
          this.window.focus();
        }
      });
    }
  }
}

new Background();
