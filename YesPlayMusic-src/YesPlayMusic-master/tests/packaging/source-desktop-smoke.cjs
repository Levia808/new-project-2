// Load the real production bundle without an installer, under an isolated profile.
// This harness is never included in the installed application.
throw new Error('BLOCKED: source desktop smoke is disabled until an independently verified QA VM/container launcher is used.');
const { app, BrowserWindow, session } = require('electron');
const fs = require('node:fs');
const path = require('node:path');

const [bundle, backend, output] = process.argv.slice(2);
if (![bundle, backend, output].every(value => value && path.isAbsolute(value))) {
  throw new Error('Usage: electron source-desktop-smoke.cjs <bundle> <backend> <new-output>');
}
fs.mkdirSync(output, { recursive: false });
const profile = path.join(output, 'profile');
fs.mkdirSync(profile);
app.setPath('userData', profile);
process.env.NETEASE_URL_BACKEND_DIR = backend;
process.env.NETEASE_URL_RUNTIME_DIR = path.join(profile, 'backend');

// Do not call real providers or the legacy loopback API from the diagnostic UI.
const uiOrigin = 'http://localhost:27232';
app.once('ready', () => {
  session.defaultSession.webRequest.onBeforeRequest(({ url }, callback) => {
    const parsed = new URL(url);
    const ui = parsed.origin === uiOrigin && !parsed.pathname.startsWith('/api/');
    callback({ cancel: !ui && !['data:', 'blob:', 'devtools:'].includes(parsed.protocol) });
  });
});

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(probe, label) {
  const until = Date.now() + 12000;
  do {
    const value = await probe();
    if (value) return value;
    await delay(75);
  } while (Date.now() < until);
  throw new Error(`Timed out: ${label}`);
}

let passed = false;
const watchdog = setTimeout(() => { console.error('Source desktop smoke timed out'); app.exit(1); }, 35000);
app.on('quit', () => { clearTimeout(watchdog); if (!passed) process.exitCode = 1; });
app.once('browser-window-created', (_, window) => {
  if (window !== BrowserWindow.getAllWindows()[0]) return;
  window.webContents.once('did-finish-load', async () => {
    try {
      const web = window.webContents;
      await waitFor(() => web.executeJavaScript(`
        location.origin === '${uiOrigin}' && !!document.querySelector('#app main') &&
        typeof window.ariaDesktop?.minimize === 'function' &&
        typeof require === 'undefined' && typeof process === 'undefined'`), 'mounted Vue application and preload');
      const state = await web.executeJavaScript(`(() => {
        const root = document.querySelector('#app').__vue__;
        if (!root?.$store?.state.player) return false;
        // A deterministic paused song, no network, decoding or device-output claim.
        const player = root.$store.state.player;
        player._currentTrack = { id: 10000000, name: 'Aria local fixture', dt: 60000, ar: [{ name: 'Offline smoke' }], al: { name: 'Test' } };
        player._enabled = true;
        return true;
      })()`);
      if (!state) throw new Error('Application Player could not be located');
      await waitFor(() => web.executeJavaScript(`(() => {
        const button = document.querySelector('.player .playing img[role="button"]');
        if (!button) return false;
        button.click(); return true;
      })()`), 'player cover button');
      await waitFor(() => web.executeJavaScript(`
        document.querySelector('#apple-now-playing-page .apple-now-playing-title')?.textContent === 'Aria local fixture'`), 'actual AppleNowPlaying lazy chunk and track title');
      const image = await window.capturePage();
      if (image.isEmpty()) throw new Error('No application screenshot was produced');
      fs.writeFileSync(path.join(output, 'source-now-playing.png'), image.toPNG());
      await web.executeJavaScript(`document.querySelector('#apple-now-playing-page .anp-toolbar button').click()`);
      await waitFor(() => web.executeJavaScript(`!document.querySelector('#apple-now-playing-page')`), 'NowPlaying unmount');
      console.log(`PASS: Electron ${process.versions.electron} source bundle, scoped preload, NowPlaying open/close and screenshot (offline fixture)`);
      passed = true;
      app.quit();
    } catch (error) {
      console.error(error.message);
      app.quit();
    }
  });
});

require(path.join(bundle, 'background.js'));
