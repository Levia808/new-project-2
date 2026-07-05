const fs = require('fs');

const pkg = JSON.parse(fs.readFileSync('package.json', 'utf8'));
const mainJs = fs.readFileSync('electron/main.js', 'utf8');
const preloadJs = fs.readFileSync('electron/preload.js', 'utf8');
const musicApiPy = fs.readFileSync('music_api.py', 'utf8');

function fail(message) {
    throw new Error(message);
}

if (!pkg.build || pkg.build.asar !== false) {
    fail('Electron packaging must disable asar so Python can run main.py from disk');
}

const files = pkg.build.files || [];
for (const required of ['electron/**/*', 'main.py', 'music_api.py', 'music_downloader.py', 'qr_login.py', 'templates/**/*', 'tools/**/*']) {
    if (!files.includes(required)) {
        fail(`Electron build files are missing ${required}`);
    }
}

const extraResources = pkg.build.extraResources || [];
const venvResource = extraResources.find((item) => item.from === '.venv');
if (!venvResource || venvResource.to !== 'app/.venv') {
    fail('Electron build must copy .venv to app/.venv so electron/main.js can find Python');
}

if (!mainJs.includes("path.join(process.resourcesPath, 'app')") ||
    !mainJs.includes("return path.resolve(__dirname, '..');")) {
    fail('getProjectRoot should resolve packaged resources and development sources explicitly');
}

if (!mainJs.includes("path.join(root, 'main.py')")) {
    fail('Electron backend startup must still launch main.py from the resolved project root');
}

if (!mainJs.includes("path: '/health'")) {
    fail('Electron backend readiness check must probe /health');
}

if (!mainJs.includes('app.requestSingleInstanceLock()') || !mainJs.includes("app.on('second-instance'")) {
    fail('Electron must use a single-instance lock to avoid duplicate backend processes');
}

if (!mainJs.includes('function focusMainWindow()') || !mainJs.includes('mainWindow.restore()') || !mainJs.includes('mainWindow.focus()')) {
    fail('Electron second-instance handling must restore and focus the existing window');
}

if (!mainJs.includes("mainWindow.on('closed'") || !mainJs.includes('mainWindow = null')) {
    fail('Electron must clear mainWindow when the window is closed');
}

if (!mainJs.includes('function getRuntimeEnv()') || !mainJs.includes("app.getPath('userData')")) {
    fail('Electron packaged runtime data must be rooted in app.getPath("userData")');
}

for (const name of ['DOWNLOADS_DIR', 'COOKIE_FILE', 'LOG_FILE']) {
    if (!mainJs.includes(name)) {
        fail(`Electron backend env is missing ${name}`);
    }
}

if (!mainJs.includes("LOG_LEVEL: process.env.LOG_LEVEL || 'WARNING'")) {
    fail('Electron packaged runtime must lower backend log verbosity by default');
}

if (!mainJs.includes('...getRuntimeEnv()')) {
    fail('Electron backend spawn env must include packaged runtime paths');
}

if (!mainJs.includes('backgroundThrottling: true')) {
    fail('Electron renderer must keep background throttling enabled');
}

if (!mainJs.includes('frame: false') || !mainJs.includes('roundedCorners: true') || !mainJs.includes("backgroundColor: '#00000000'")) {
    fail('Electron main window must be frameless, rounded, and transparent for the custom titlebar');
}

if (!mainJs.includes('new Tray(iconPath)') || !mainJs.includes("mainWindow.on('close'") || !mainJs.includes('event.preventDefault()') || !mainJs.includes('mainWindow.hide()')) {
    fail('Electron close behavior must minimize to the system tray instead of quitting');
}

for (const ipcName of ['window-minimize', 'window-toggle-fullscreen', 'window-close-to-tray']) {
    if (!mainJs.includes(`ipcMain.handle('${ipcName}'`)) {
        fail(`Electron main process is missing ${ipcName} IPC`);
    }
}

if (!mainJs.includes('function getBackendStdio()') ||
    !mainJs.includes("return ['ignore', 'ignore', 'ignore'];") ||
    !mainJs.includes("return ['ignore', 'pipe', 'pipe'];")) {
    fail('Electron backend stdio must ignore packaged streams and keep development streams piped');
}

if (!mainJs.includes("[backend:stdout]") ||
    !mainJs.includes("[backend:stderr]") ||
    /backendProcess\.std(out|err)[\s\S]{0,220}console\./.test(mainJs)) {
    fail('Electron backend output must be written to startup logs without console pipe writes');
}

if (!mainJs.includes('stdio: getBackendStdio()')) {
    fail('Electron backend spawn must use getBackendStdio()');
}

if (!mainJs.includes("path.join(process.resourcesPath, 'app')") || !mainJs.includes('function getPreloadPath(root)')) {
    fail('Packaged Electron should resolve app resources from process.resourcesPath');
}

if (!mainJs.includes('backendProcess.stdout?.on') || !mainJs.includes('backendProcess.stderr?.on') ||
    !mainJs.includes('electron-backend-startup.log') || !mainJs.includes('lastBackendStartupError')) {
    fail('Electron backend startup failures must write and show a readable diagnostic log');
}

if (!mainJs.includes('setWindowOpenHandler') || !mainJs.includes('shell.openExternal(url)')) {
    fail('Electron must route external links and app deep links through shell.openExternal');
}

if (!mainJs.includes("ipcMain.handle('show-item-in-folder'") || !mainJs.includes('shell.showItemInFolder(target)')) {
    fail('Electron main process must expose a show-item-in-folder IPC handler');
}

if (!mainJs.includes("ipcMain.handle('netease-web-login'") ||
    !mainJs.includes('function openEmbeddedNeteaseLogin') ||
    !mainJs.includes('function createBackendQrLogin') ||
    !mainJs.includes('function embeddedQrLoginHtml') ||
    !mainJs.includes("postJson(port, '/api/qr-login/create'") ||
    !mainJs.includes("postJson(port, '/api/qr-login/wait'") ||
    !mainJs.includes('qrImage: response.data.data.qr_image') ||
    !mainJs.includes('probe_account: false') ||
    !mainJs.includes('data:text/html;charset=utf-8') ||
    !mainJs.includes("method: 'embedded_web_qr_login'")) {
    fail('Electron main process must render a local QR image and persist its Cookie through backend QR wait');
}

if (!preloadJs.includes('showItemInFolder') || !preloadJs.includes("ipcRenderer.invoke('show-item-in-folder'")) {
    fail('Electron preload must expose showItemInFolder through contextBridge');
}

if (!preloadJs.includes('neteaseWebLogin') || !preloadJs.includes("ipcRenderer.invoke('netease-web-login'")) {
    fail('Electron preload must expose embedded NetEase web login through contextBridge');
}

if (!musicApiPy.includes('def get_cookie_write_file_path')) {
    fail('music_api.py must include get_cookie_write_file_path required by main.py member cookie persistence');
}

for (const exposed of ['minimizeWindow', 'toggleFullscreen', 'closeToTray']) {
    if (!preloadJs.includes(exposed)) {
        fail(`Electron preload must expose ${exposed}`);
    }
}
if (!preloadJs.includes('onFullscreenChanged') ||
    !preloadJs.includes("ipcRenderer.on('window-fullscreen-changed'") ||
    !preloadJs.includes("ipcRenderer.removeListener('window-fullscreen-changed'")) {
    fail('Electron preload must expose a removable fullscreen state listener');
}
if (!mainJs.includes("mainWindow.on('enter-full-screen'") ||
    !mainJs.includes("mainWindow.on('leave-full-screen'") ||
    !mainJs.includes("webContents.send('window-fullscreen-changed'")) {
    fail('Electron main process must notify renderer when fullscreen state changes');
}

console.log('electron packaging checks passed');
