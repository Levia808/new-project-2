const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const win = read('src/components/Win32Titlebar.vue');
const linux = read('src/components/LinuxTitlebar.vue');
const app = read('src/App.vue');
const nav = read('src/components/Navbar.vue');

for (const titlebar of [win, linux]) {
  assert(
    titlebar.includes('class="button minimize"') &&
      titlebar.includes('class="button max-restore"') &&
      titlebar.includes('class="button close"'),
    'titlebar must render minimize, maximize/restore, and close buttons'
  );
  assert(
    titlebar.includes('<svg viewBox="0 0 24 24"') &&
      titlebar.includes('stroke: currentColor;') &&
      titlebar.includes('transform: translateY(calc(-2px * var(--titlebar-control-scale)));') &&
      titlebar.includes('background: transparent;') &&
      titlebar.includes('box-shadow: none;') &&
      titlebar.includes('rgba(255, 92, 92, 0.98)') &&
      titlebar.includes('top: calc(8px * var(--titlebar-control-scale));') &&
      titlebar.includes('right: 14px;') &&
      titlebar.includes('height: calc(28px * var(--titlebar-control-scale));') &&
      titlebar.includes('-webkit-app-region: no-drag;'),
    'titlebar buttons must use bare SVG hover feedback'
  );
  assert(
    !titlebar.includes('left: 0;') &&
      !titlebar.includes('right: 0;') &&
      !titlebar.includes('border-bottom: 1px solid'),
    'titlebar must not render a full-width Windows titlebar strip'
  );
}

assert(
  app.includes("import Win32Titlebar from './components/Win32Titlebar.vue';") &&
    app.includes('class="window-drag-bar"') &&
    app.includes('v-show="showNavbar && showWin32Titlebar"') &&
    app.includes('#app.compact-navbar .window-drag-bar') &&
    app.includes('height: 32px;') &&
    app.includes('z-index: 230;') &&
    app.includes('-webkit-app-region: drag;') &&
    app.includes('<Win32Titlebar v-show="showNavbar && showWin32Titlebar" />') &&
    app.includes("window.require('os').platform() === 'win32'"),
  'win32 titlebar must mount from App.vue using runtime platform detection'
);

assert(
  !nav.includes('<Win32Titlebar') &&
    !nav.includes('enableWin32Titlebar') &&
    !nav.includes("import Win32Titlebar from '@/components/Win32Titlebar.vue';"),
  'navbar must not own or conditionally suppress the win32 titlebar'
);

assert(
  win.includes('function getIpcRenderer()') &&
    win.includes("window.require('electron').ipcRenderer") &&
    win.includes('if (!ipcRenderer) return;') &&
    !win.includes('process.env.IS_ELECTRON === true'),
  'win32 titlebar IPC must use runtime electron detection instead of IS_ELECTRON gate'
);

assert(
  nav.includes('top: 28px;') &&
    nav.includes('z-index: 100;') &&
    nav.includes('background: transparent;') &&
    !nav.includes('background-color: var(--color-navbar-bg);') &&
    !nav.includes('backdrop-filter: saturate(180%) blur(20px);') &&
    !nav.includes('border-bottom: 1px solid rgba(255, 255, 255, 0.04);'),
  'navbar must not reserve or render a Windows-style titlebar strip'
);

assert(
  win.includes("ipcRenderer.send('minimize')") &&
    win.includes("ipcRenderer.send('maximizeOrUnmaximize')") &&
    win.includes("ipcRenderer.send('close')") &&
    linux.includes("ipcRenderer.send('minimize')") &&
    linux.includes("ipcRenderer.send('maximizeOrUnmaximize')") &&
    linux.includes("ipcRenderer.send('close')"),
  'titlebar buttons must keep existing window actions'
);

console.log('Titlebar controls contract check passed.');
