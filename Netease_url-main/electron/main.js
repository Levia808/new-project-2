const { app, BrowserWindow, dialog, ipcMain, shell, Menu, Tray, screen } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');

const DEFAULT_PORT = 51230;
const START_TIMEOUT_MS = 30000;
const EXPECTED_RUNTIME_VERSION = 'v40_20260627_homefeed_content_expand';
const APP_ICON_NAME = 'v1_20260621_netease-url.ico';
const NETEASE_LOGIN_URL = 'https://music.163.com/#/login';
const NETEASE_QR_WEB_URL = 'https://music.163.com/login?codekey=';
const NETEASE_COOKIE_URL = 'https://music.163.com';
const NETEASE_COOKIE_NAMES = ['MUSIC_U', '__csrf', 'NMTID', '_ntes_nnid', '_ntes_nuid'];

let mainWindow = null;
let backendProcess = null;
let tray = null;
let isQuitting = false;
let lastBackendStartupError = '';
let windowControlExpanded = false;
let windowControlNormalBounds = null;
let activeWindowDrag = null;
let windowBoundsAnimationToken = 0;
let windowBoundsAnimationInProgress = false;
const bootstrapLogPath = path.join(
  process.env.APPDATA || process.env.LOCALAPPDATA || os.tmpdir(),
  'netease-url-desktop',
  'runtime',
  'logs',
  'electron-main-bootstrap.log',
);
const earlyLocalLogPath = path.join(__dirname, '..', 'runtime', 'logs', 'electron-main-early.log');

function appendEarlyCrashLog(message) {
  try {
    fs.mkdirSync(path.dirname(bootstrapLogPath), { recursive: true });
    fs.appendFileSync(bootstrapLogPath, `[${new Date().toISOString()}] ${message}\n`, 'utf8');
    fs.mkdirSync(path.dirname(earlyLocalLogPath), { recursive: true });
    fs.appendFileSync(earlyLocalLogPath, `[${new Date().toISOString()}] ${message}\n`, 'utf8');
    if (app && app.isReady && app.isReady()) {
      const base = path.join(app.getPath('userData'), 'runtime', 'logs');
      fs.mkdirSync(base, { recursive: true });
      fs.appendFileSync(path.join(base, 'electron-main-crash.log'), `[${new Date().toISOString()}] ${message}\n`, 'utf8');
    }
  } catch (error) {
    // There is no reliable stdio in packaged Electron during early startup.
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function easeOutCubic(t) {
  const next = 1 - Math.pow(1 - clamp(t, 0, 1), 3);
  return clamp(next, 0, 1);
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function getWindowWorkArea(win) {
  try {
    const display = screen.getDisplayMatching(win.getBounds());
    if (display && display.workArea) {
      return display.workArea;
    }
  } catch (error) {
    appendEarlyCrashLog(`getWindowWorkArea failed: ${error && error.stack ? error.stack : String(error)}`);
  }
  return screen.getPrimaryDisplay().workArea;
}

function getFallbackWindowBounds() {
  const workArea = screen.getPrimaryDisplay().workArea;
  const width = Math.min(1320, Math.max(960, workArea.width - 80));
  const height = Math.min(860, Math.max(720, workArea.height - 80));
  return {
    width,
    height,
    x: Math.round(workArea.x + (workArea.width - width) / 2),
    y: Math.round(workArea.y + (workArea.height - height) / 2),
  };
}

async function animateWindowBounds(targetBounds, duration = 220) {
  if (!mainWindow || mainWindow.isDestroyed()) {
    return false;
  }
  windowBoundsAnimationInProgress = true;
  const startBounds = mainWindow.getBounds();
  const endBounds = {
    x: Math.round(targetBounds.x),
    y: Math.round(targetBounds.y),
    width: Math.round(targetBounds.width),
    height: Math.round(targetBounds.height),
  };
  if (
    startBounds.x === endBounds.x &&
    startBounds.y === endBounds.y &&
    startBounds.width === endBounds.width &&
    startBounds.height === endBounds.height
  ) {
    windowBoundsAnimationInProgress = false;
    return true;
  }
  const token = ++windowBoundsAnimationToken;
  const steps = Math.max(10, Math.round(duration / 16));
  for (let index = 1; index <= steps; index += 1) {
    if (!mainWindow || mainWindow.isDestroyed() || token !== windowBoundsAnimationToken) {
      windowBoundsAnimationInProgress = false;
      return false;
    }
    const progress = easeOutCubic(index / steps);
    const nextBounds = {
      x: Math.round(lerp(startBounds.x, endBounds.x, progress)),
      y: Math.round(lerp(startBounds.y, endBounds.y, progress)),
      width: Math.round(lerp(startBounds.width, endBounds.width, progress)),
      height: Math.round(lerp(startBounds.height, endBounds.height, progress)),
    };
    mainWindow.setBounds(nextBounds, false);
    if (index < steps) {
      await sleep(Math.max(8, Math.round(duration / steps)));
    }
  }
  if (mainWindow && !mainWindow.isDestroyed() && token === windowBoundsAnimationToken) {
    mainWindow.setBounds(endBounds, false);
  }
  windowBoundsAnimationInProgress = false;
  return true;
}

process.on('uncaughtException', (error) => {
  appendEarlyCrashLog(`uncaughtException: ${error && error.stack ? error.stack : String(error)}`);
});

process.on('unhandledRejection', (reason) => {
  appendEarlyCrashLog(`unhandledRejection: ${reason && reason.stack ? reason.stack : String(reason)}`);
});

appendEarlyCrashLog(`main loaded packaged=${app.isPackaged} resourcesPath=${process.resourcesPath} argv=${process.argv.join(' ')}`);

const singleInstanceLock = app.requestSingleInstanceLock();
appendEarlyCrashLog(`singleInstanceLock=${singleInstanceLock}`);
if (!singleInstanceLock) {
  app.quit();
}

ipcMain.handle('show-item-in-folder', async (_event, filePath) => {
  const target = String(filePath || '').trim();
  if (!target || !fs.existsSync(target)) {
    return { success: false, error: 'File does not exist' };
  }
  shell.showItemInFolder(target);
  return { success: true };
});

ipcMain.handle('window-minimize', () => {
  appendStartupLog(getProjectRoot(), 'window control ipc: minimize');
  if (!mainWindow) {
    return { success: false, reason: 'NO_WINDOW' };
  }
  mainWindow.minimize();
  return { success: true };
});

ipcMain.handle('window-toggle-fullscreen', async () => {
  appendStartupLog(getProjectRoot(), 'window control ipc: toggle fullscreen');
  if (!mainWindow) {
    return { success: false, fullscreen: false };
  }
  const fullscreen = !windowControlExpanded;
  if (fullscreen) {
    windowControlNormalBounds = mainWindow.getBounds();
    windowControlExpanded = true;
    await animateWindowBounds(getWindowWorkArea(mainWindow), 240);
    mainWindow.webContents.send('window-fullscreen-changed', true);
  } else {
    windowControlExpanded = false;
    const fallbackBounds = windowControlNormalBounds || getFallbackWindowBounds();
    await animateWindowBounds(fallbackBounds, 220);
    mainWindow.webContents.send('window-fullscreen-changed', false);
  }
  return { success: true, fullscreen };
});

ipcMain.handle('window-is-fullscreen', () => {
  return { success: true, fullscreen: !!mainWindow && (windowControlExpanded || mainWindow.isFullScreen() || mainWindow.isMaximized()) };
});

ipcMain.handle('window-close-to-tray', () => {
  appendStartupLog(getProjectRoot(), 'window control ipc: close to tray');
  if (!mainWindow) {
    return { success: false, reason: 'NO_WINDOW' };
  }
  mainWindow.hide();
  return { success: true };
});

ipcMain.handle('window-drag-begin', (_event, point = {}) => {
  if (!mainWindow || mainWindow.isMaximized() || mainWindow.isFullScreen()) {
    activeWindowDrag = null;
    return { success: false };
  }
  const bounds = mainWindow.getBounds();
  activeWindowDrag = {
    startScreenX: Number(point.screenX) || 0,
    startScreenY: Number(point.screenY) || 0,
    startX: bounds.x,
    startY: bounds.y,
    width: bounds.width,
    height: bounds.height,
  };
  return { success: true };
});

ipcMain.handle('window-drag-move', (_event, point = {}) => {
  if (!mainWindow || !activeWindowDrag) {
    return { success: false };
  }
  const screenX = Number(point.screenX) || activeWindowDrag.startScreenX;
  const screenY = Number(point.screenY) || activeWindowDrag.startScreenY;
  const nextX = Math.round(activeWindowDrag.startX + screenX - activeWindowDrag.startScreenX);
  const nextY = Math.round(activeWindowDrag.startY + screenY - activeWindowDrag.startScreenY);
  mainWindow.setBounds({
    x: nextX,
    y: nextY,
    width: activeWindowDrag.width,
    height: activeWindowDrag.height,
  }, false);
  return { success: true, x: nextX, y: nextY, width: activeWindowDrag.width, height: activeWindowDrag.height };
});

ipcMain.handle('window-drag-end', () => {
  activeWindowDrag = null;
  return { success: true };
});

ipcMain.handle('window-control-debug', (_event, payload = {}) => {
  const action = String(payload.action || 'unknown').slice(0, 80);
  const phase = String(payload.phase || 'unknown').slice(0, 80);
  appendStartupLog(getProjectRoot(), `window control renderer: ${phase} ${action}`);
  return { success: true };
});

ipcMain.handle('netease-web-login', async (_event, options = {}) => {
  return openEmbeddedNeteaseLogin(options);
});

function isPackaged() {
  return app.isPackaged;
}

function getProjectRoot() {
  if (isPackaged()) {
    return path.join(process.resourcesPath, 'app');
  }
  return path.resolve(__dirname, '..');
}

function getPreloadPath(root) {
  return path.join(root, 'electron', 'preload.js');
}

function getEnvFile(root) {
  return path.join(root, '.env');
}

function getIconPath(root) {
  const iconPath = path.join(root, 'assets', 'icons', APP_ICON_NAME);
  return fs.existsSync(iconPath) ? iconPath : null;
}

function createTray(root) {
  if (tray) {
    return;
  }
  const iconPath = getIconPath(root);
  if (!iconPath) {
    return;
  }
  tray = new Tray(iconPath);
  tray.setToolTip('Netease Music');
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: '显示 Netease Music', click: focusMainWindow },
    {
      label: '退出',
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]));
  tray.on('click', focusMainWindow);
}

function normalizeNeteaseCookie(cookie) {
  const name = String(cookie?.name || '').trim();
  const value = String(cookie?.value || '').trim();
  if (!NETEASE_COOKIE_NAMES.includes(name) || !value) {
    return null;
  }
  const domain = String(cookie?.domain || '').replace(/^\./, '').toLowerCase();
  const priority = domain === 'music.163.com' || domain.endsWith('.music.163.com')
    ? 40
    : domain === '163.com' || domain.endsWith('.163.com')
      ? 30
      : domain === '126.net' || domain.endsWith('.126.net')
        ? 20
        : 0;
  if (!priority) {
    return null;
  }
  return { name, value, priority };
}

async function collectNeteaseCookies(session) {
  const rawCookies = await session.cookies.get({});
  const selected = new Map();
  for (const cookie of rawCookies) {
    const normalized = normalizeNeteaseCookie(cookie);
    if (!normalized) {
      continue;
    }
    const previous = selected.get(normalized.name);
    if (!previous || normalized.priority >= previous.priority) {
      selected.set(normalized.name, normalized);
    }
  }
  return Object.fromEntries(Array.from(selected.entries()).map(([name, item]) => [name, item.value]));
}

function buildCookieText(cookies) {
  return Object.entries(cookies)
    .filter(([key, value]) => key && value)
    .map(([key, value]) => `${key}=${value}`)
    .join('; ');
}

function postJson(port, pathname, body, timeoutMs = 20000) {
  const payload = Buffer.from(JSON.stringify(body || {}), 'utf8');
  return new Promise((resolve) => {
    const req = http.request({
      host: '127.0.0.1',
      port,
      path: pathname,
      method: 'POST',
      timeout: timeoutMs,
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': payload.length,
      },
    }, (res) => {
      const chunks = [];
      res.on('data', (chunk) => chunks.push(chunk));
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        try {
          resolve({ ok: res.statusCode >= 200 && res.statusCode < 300, statusCode: res.statusCode, data: JSON.parse(text) });
        } catch (error) {
          resolve({ ok: false, statusCode: res.statusCode, error: text || String(error) });
        }
      });
    });
    req.on('timeout', () => {
      req.destroy();
      resolve({ ok: false, error: 'Backend request timed out' });
    });
    req.on('error', (error) => resolve({ ok: false, error: error.message }));
    req.write(payload);
    req.end();
  });
}

async function persistEmbeddedLoginCookies(cookies, options) {
  const cookieText = buildCookieText(cookies);
  if (!cookieText.includes('MUSIC_U=')) {
    return { success: false, error: 'MUSIC_U was not found in the embedded NetEase login session' };
  }
  const port = Number(process.env.ELECTRON_PORT || DEFAULT_PORT);
  const response = await postJson(port, '/api/member-cookie', {
    cookie: cookieText,
    verify_parse: true,
    song_id: options.songId || options.song_id || '33894312',
    level: options.level || 'lossless',
    fallback_song_ids: options.fallbackSongIds || options.fallback_song_ids || '185668,33894312',
    download: Boolean(options.download),
  }, 120000);
  if (!response.ok || !response.data || response.data.status !== 200) {
    return {
      success: false,
      error: response.data?.message || response.error || 'Backend rejected embedded login Cookie',
      backend: response.data,
    };
  }
  return {
    success: true,
    cookie_count: Object.keys(cookies).length,
    has_music_u: true,
    data: response.data.data,
  };
}

async function createBackendQrLogin(port) {
  const response = await postJson(port, '/api/qr-login/create', { force_login: true });
  if (!response.ok || !response.data || response.data.status !== 200 || !response.data.data?.qr_key) {
    return {
      success: false,
      error: response.data?.message || response.error || 'Backend failed to create NetEase QR login',
    };
  }
  return {
    success: true,
    qrKey: response.data.data.qr_key,
    qrProvider: response.data.data.qr_provider || 'eapi',
    qrUrl: response.data.data.qr_url || `${NETEASE_QR_WEB_URL}${response.data.data.qr_key}`,
    qrImage: response.data.data.qr_image || '',
    qrImageUrl: response.data.data.qr_image_url || '',
    appQrUrl: response.data.data.app_qr_url || '',
    qrScanUrl: response.data.data.qr_scan_url || '',
  };
}

async function waitBackendQrLogin(port, qrLogin, options) {
  const timeoutSeconds = Math.max(30, Math.min(Number(options.timeout || 240), 300));
  const response = await postJson(port, '/api/qr-login/wait', {
    qr_key: qrLogin.qrKey,
    qr_provider: qrLogin.qrProvider,
    timeout: timeoutSeconds,
    interval: 2,
    probe_account: false,
    verify_parse: true,
    song_id: options.songId || options.song_id || '33894312',
    level: options.level || 'lossless',
    fallback_song_ids: options.fallbackSongIds || options.fallback_song_ids || '185668,33894312',
    download: Boolean(options.download),
  }, (timeoutSeconds + 20) * 1000);
  if (!response.ok || !response.data || response.data.status !== 200) {
    return {
      success: false,
      error: response.data?.message || response.error || 'Backend QR login wait failed',
      backend: response.data,
    };
  }
  return {
    success: true,
    method: 'embedded_web_qr_login',
    has_music_u: Boolean(response.data.data?.member?.cookie?.has_music_u),
    data: response.data.data,
  };
}

function escapeHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function absoluteBackendUrl(port, value) {
  const text = String(value || '').trim();
  if (text.startsWith('/')) {
    return `http://127.0.0.1:${port}${text}`;
  }
  return text;
}

function embeddedQrLoginHtml(qrLogin, port) {
  const image = qrLogin.qrImage || qrLogin.qrImageUrl;
  const fallback = absoluteBackendUrl(port, qrLogin.qrImageUrl);
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: http://127.0.0.1:*; style-src 'unsafe-inline'; script-src 'unsafe-inline';">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>网易云扫码登录</title>
  <style>
    html, body { margin: 0; height: 100%; background: #f5f5f2; color: #181818; font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    body { display: grid; place-items: center; }
    main { width: min(340px, calc(100vw - 48px)); text-align: center; }
    h1 { margin: 0 0 8px; font-size: 20px; font-weight: 650; letter-spacing: 0; }
    p { margin: 0 0 18px; color: #666; }
    .qr { width: 236px; height: 236px; margin: 0 auto 18px; display: grid; place-items: center; background: #fff; border: 1px solid #deded8; border-radius: 8px; }
    img { width: 212px; height: 212px; display: block; }
    .state { color: #333; font-size: 13px; }
  </style>
</head>
<body>
  <main>
    <h1>网易云音乐登录</h1>
    <p>使用网易云音乐 App 扫码并在手机上确认。</p>
    <div class="qr"><img id="qr" alt="网易云登录二维码" src="${escapeHtml(image)}" data-fallback="${escapeHtml(fallback)}"></div>
    <div class="state">扫码成功后窗口会自动关闭</div>
  </main>
  <script>
    const qr = document.getElementById('qr');
    qr.addEventListener('error', () => {
      const fallback = qr.getAttribute('data-fallback');
      if (fallback && qr.src !== fallback) {
        qr.src = fallback;
      }
    });
  </script>
</body>
</html>`;
}

async function openEmbeddedNeteaseLogin(options = {}) {
  if (!mainWindow) {
    return { success: false, error: 'Main window is not ready' };
  }

  const port = Number(process.env.ELECTRON_PORT || DEFAULT_PORT);
  const qrLogin = await createBackendQrLogin(port);
  if (!qrLogin.success) {
    return qrLogin;
  }

  return new Promise((resolve) => {
    const loginWindow = new BrowserWindow({
      width: 430,
      height: 540,
      minWidth: 390,
      minHeight: 500,
      parent: mainWindow,
      modal: false,
      title: '网易云扫码登录',
      autoHideMenuBar: true,
      webPreferences: {
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
      },
    });

    let resolved = false;

    async function finish(result) {
      if (resolved) {
        return;
      }
      resolved = true;
      if (!loginWindow.isDestroyed()) {
        loginWindow.close();
      }
      resolve(result);
    }

    loginWindow.on('closed', () => {
      if (!resolved) {
        finish({
          success: false,
          method: 'embedded_local_qr_login',
          stage: 'window_closed',
          error: '扫码登录窗口已关闭，尚未完成 Cookie 写入',
        });
      }
    });

    waitBackendQrLogin(port, qrLogin, options).then(finish);
    loginWindow.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(embeddedQrLoginHtml(qrLogin, port))}`);
  });
}

function ensureEnv(root, port) {
  const envFile = getEnvFile(root);
  const example = path.join(root, '.env.example');
  if (!fs.existsSync(envFile) && fs.existsSync(example)) {
    fs.copyFileSync(example, envFile);
  }
  return envFile;
}

function getRuntimeEnv() {
  if (!isPackaged()) {
    return {};
  }

  const runtimeRoot = path.join(app.getPath('userData'), 'runtime');
  return {
    DOWNLOADS_DIR: process.env.DOWNLOADS_DIR || path.join(runtimeRoot, 'downloads'),
    COOKIE_FILE: process.env.COOKIE_FILE || path.join(runtimeRoot, 'config', 'cookie.txt'),
    LOG_FILE: process.env.LOG_FILE || path.join(runtimeRoot, 'logs', 'music_api.log'),
    LOG_LEVEL: process.env.LOG_LEVEL || 'WARNING',
    LOG_MAX_BYTES: process.env.LOG_MAX_BYTES || String(2 * 1024 * 1024),
    LOG_BACKUP_COUNT: process.env.LOG_BACKUP_COUNT || '3',
  };
}

function getBackendStdio() {
  if (isPackaged()) {
    return ['ignore', 'ignore', 'ignore'];
  }
  return ['ignore', 'pipe', 'pipe'];
}

function getStartupLogPath(root) {
  if (isPackaged()) {
    return path.join(app.getPath('userData'), 'runtime', 'logs', 'electron-backend-startup.log');
  }
  return path.join(root, 'runtime', 'logs', 'electron-backend-startup.log');
}

function appendStartupLog(root, message) {
  try {
    const logPath = getStartupLogPath(root);
    fs.mkdirSync(path.dirname(logPath), { recursive: true });
    fs.appendFileSync(logPath, `[${new Date().toISOString()}] ${message}\n`, 'utf8');
  } catch (error) {
    // Avoid crashing packaged Electron when stdio is detached or already closed.
  }
}

function formatBackendTail(output) {
  return String(output || '').split(/\r?\n/).filter(Boolean).slice(-12).join('\n');
}

function getPythonExecutable(root) {
  const winVenvPython = path.join(root, '.venv', 'Scripts', 'python.exe');
  if (fs.existsSync(winVenvPython)) {
    return winVenvPython;
  }
  const unixVenvPython = path.join(root, '.venv', 'bin', 'python');
  if (fs.existsSync(unixVenvPython)) {
    return unixVenvPython;
  }
  return process.platform === 'win32' ? 'python' : 'python3';
}

function requestHealth(port) {
  return new Promise((resolve) => {
    const req = http.get({
      host: '127.0.0.1',
      port,
      path: '/health',
      timeout: 1500,
    }, (res) => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 500);
    });
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
    req.on('error', () => resolve(false));
  });
}

function requestRuntimeVersion(port) {
  return new Promise((resolve) => {
    const req = http.get({
      host: '127.0.0.1',
      port,
      path: '/api/runtime/version',
      timeout: 1500,
    }, (res) => {
      const chunks = [];
      res.on('data', (chunk) => chunks.push(chunk));
      res.on('end', () => {
        try {
          const payload = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          resolve(payload?.data?.version || '');
        } catch (error) {
          resolve('');
        }
      });
    });
    req.on('timeout', () => {
      req.destroy();
      resolve('');
    });
    req.on('error', () => resolve(''));
  });
}

async function requestCurrentBackend(port) {
  if (!(await requestHealth(port))) {
    return { reachable: false, current: false, version: '' };
  }
  const version = await requestRuntimeVersion(port);
  return {
    reachable: true,
    current: version === EXPECTED_RUNTIME_VERSION,
    version,
  };
}

async function findBackendPort(startPort) {
  for (let offset = 0; offset < 12; offset += 1) {
    const port = startPort + offset;
    const state = await requestCurrentBackend(port);
    if (state.current) {
      return { port, reuse: true };
    }
    if (!state.reachable) {
      return { port, reuse: false };
    }
  }
  return { port: startPort + 12, reuse: false };
}

async function waitForBackend(port) {
  const deadline = Date.now() + START_TIMEOUT_MS;
  while (Date.now() < deadline) {
    const state = await requestCurrentBackend(port);
    if (state.current) {
      return true;
    }
    await new Promise((resolve) => setTimeout(resolve, 400));
  }
  return false;
}

function startBackend(root, port) {
  const python = getPythonExecutable(root);
  const mainPy = path.join(root, 'main.py');
  if (!fs.existsSync(mainPy)) {
    throw new Error(`未找到后端入口：${mainPy}`);
  }

  ensureEnv(root, port);
  lastBackendStartupError = '';

  const env = {
    ...process.env,
    ...getRuntimeEnv(),
    HOST: '127.0.0.1',
    PORT: String(port),
    PYTHONIOENCODING: 'utf-8',
    ELECTRON_DESKTOP: '1',
  };

  appendStartupLog(root, `starting backend root=${root} python=${python} port=${port}`);

  let stdoutTail = '';
  let stderrTail = '';
  backendProcess = spawn(python, [mainPy], {
    cwd: root,
    env,
    windowsHide: true,
    stdio: getBackendStdio(),
  });

  backendProcess.stdout?.on('data', (chunk) => {
    const text = chunk.toString();
    stdoutTail = `${stdoutTail}${text}`.slice(-6000);
    appendStartupLog(root, `[backend:stdout] ${text.trimEnd()}`);
  });
  backendProcess.stderr?.on('data', (chunk) => {
    const text = chunk.toString();
    stderrTail = `${stderrTail}${text}`.slice(-6000);
    appendStartupLog(root, `[backend:stderr] ${text.trimEnd()}`);
  });
  backendProcess.on('exit', (code, signal) => {
    const tail = formatBackendTail(stderrTail || stdoutTail);
    lastBackendStartupError = tail || `backend exited before health check: code=${code} signal=${signal}`;
    appendStartupLog(root, `backend exited code=${code} signal=${signal}\n${tail}`);
    if (backendProcess) {
      appendStartupLog(root, `backend process exit observed code=${code} signal=${signal}`);
    }
    backendProcess = null;
  });
}

async function ensureBackend(port) {
  const root = getProjectRoot();
  const selected = await findBackendPort(port);
  if (selected.reuse) {
    process.env.ELECTRON_PORT = String(selected.port);
    appendStartupLog(root, `reusing current backend port=${selected.port} version=${EXPECTED_RUNTIME_VERSION}`);
    return selected.port;
  }
  process.env.ELECTRON_PORT = String(selected.port);
  appendStartupLog(root, `starting new backend port=${selected.port} expectedVersion=${EXPECTED_RUNTIME_VERSION}`);
  startBackend(root, selected.port);
  return (await waitForBackend(selected.port)) ? selected.port : 0;
}

function createWindow(port) {
  const root = getProjectRoot();
  const iconPath = getIconPath(root);
  appendStartupLog(root, `creating BrowserWindow port=${port}`);
  mainWindow = new BrowserWindow({
    width: 1320,
    height: 860,
    minWidth: 1060,
    minHeight: 720,
    title: 'Netease URL',
    frame: false,
    transparent: true,
    roundedCorners: true,
    backgroundColor: '#00000000',
    autoHideMenuBar: true,
    ...(iconPath ? { icon: iconPath } : {}),
    webPreferences: {
      preload: getPreloadPath(root),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      backgroundThrottling: true,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  mainWindow.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    appendStartupLog(root, `renderer did-fail-load code=${errorCode} desc=${errorDescription} url=${validatedURL}`);
  });

  mainWindow.webContents.on('render-process-gone', (_event, details) => {
    appendStartupLog(root, `renderer gone reason=${details.reason} exitCode=${details.exitCode}`);
  });

  mainWindow.on('close', (event) => {
    appendStartupLog(root, `window close requested isQuitting=${isQuitting}`);
    if (!isQuitting) {
      event.preventDefault();
      mainWindow.hide();
      appendStartupLog(root, 'window hidden to tray');
    }
  });

  mainWindow.on('closed', () => {
    appendStartupLog(root, 'window closed');
    mainWindow = null;
  });

  mainWindow.on('enter-full-screen', () => {
    mainWindow?.webContents.send('window-fullscreen-changed', true);
  });

  mainWindow.on('leave-full-screen', () => {
    mainWindow?.webContents.send('window-fullscreen-changed', false);
  });

  mainWindow.on('maximize', () => {
    windowControlExpanded = true;
    mainWindow?.webContents.send('window-fullscreen-changed', true);
  });

  mainWindow.on('unmaximize', () => {
    windowControlExpanded = false;
    mainWindow?.webContents.send('window-fullscreen-changed', false);
  });

  createTray(root);
  appendStartupLog(root, `loading renderer http://127.0.0.1:${port}/`);
  mainWindow.loadURL(`http://127.0.0.1:${port}/`);
}

function focusMainWindow() {
  if (!mainWindow) {
    return;
  }
  if (mainWindow.isMinimized()) {
    mainWindow.restore();
  }
  mainWindow.show();
  mainWindow.focus();
}

async function boot() {
  appendEarlyCrashLog('boot started');
  const port = Number(process.env.ELECTRON_PORT || DEFAULT_PORT);
  const ready = await ensureBackend(port);
  appendEarlyCrashLog(`backend ready=${ready} port=${port}`);
  if (!ready) {
    const root = getProjectRoot();
    const startupLogPath = getStartupLogPath(root);
    const detail = lastBackendStartupError
      ? `\n\n后端错误摘要：\n${lastBackendStartupError}`
      : '';
    dialog.showErrorBox(
      '启动失败',
      `无法启动本地网易云解析服务。\n\n请确认 Python 依赖已安装，或先运行 start-web.bat 完成本地环境初始化。\n\n启动日志：${startupLogPath}${detail}`
    );
    app.quit();
    return;
  }
  createWindow(port);
  appendEarlyCrashLog('window created');
}

if (process.platform === 'win32') {
  app.setAppUserModelId('local.netease-url.desktop');
}

app.whenReady().then(boot);

app.on('second-instance', () => {
  focusMainWindow();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    const port = Number(process.env.ELECTRON_PORT || DEFAULT_PORT);
    createWindow(port);
  }
});

app.on('before-quit', () => {
  appendEarlyCrashLog('before-quit');
  isQuitting = true;
  if (backendProcess) {
    const proc = backendProcess;
    backendProcess = null;
    proc.kill();
  }
});

app.on('will-quit', (_event, exitCode) => {
  appendEarlyCrashLog(`will-quit exitCode=${exitCode}`);
});

app.on('window-all-closed', () => {
  // The close button hides the frameless window to the tray; the tray menu owns explicit exit.
});
