// Runs the real Dexie store, Vue component, and Canvas2D in an isolated Electron renderer.
// Provider and Player responses are deterministic fixtures, not installed-app or audio acceptance.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { build } = require('esbuild');
const compiler = require('vue-template-compiler');
const stripWith = require('vue-template-es2015-compiler');
const project = path.resolve(__dirname, '..');

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-renderer-test-'));
  const outfile = path.join(temp, 'fixture.js');
  const component = path.join(project, 'src/views/appleNowPlaying/NowPlaying.vue');
  const html = path.join(temp, 'index.html');
  const screenshot = process.env.ARIA_FIXTURE_SCREENSHOT || '';
  if (screenshot && (!path.isAbsolute(screenshot) || fs.existsSync(screenshot))) {
    throw new Error('Use a new absolute ARIA_FIXTURE_SCREENSHOT file');
  }
  fs.writeFileSync(html, `<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:;"><link rel="stylesheet" href="fixture.css">${screenshot ? '<meta name="aria-fixture-screenshot">' : ''}<div id="fixture"></div><script src="fixture.js"></script>`);
  await build({
    absWorkingDir: project, bundle: true, outfile, target: 'chrome91',
    stdin: { contents: fs.readFileSync(path.join(__dirname, 'fixtures/rendererAria.js'), 'utf8'), resolveDir: project },
    define: { 'process.env.NODE_ENV': '"production"' },
    alias: { '@': path.join(project, 'src'), 'aria-now-playing': component },
    plugins: [{ name: 'test-fixtures', setup(api) {
      api.onResolve({ filter: /^@\/api\/track$/ }, () => ({ path: 'track', namespace: 'fixture' }));
      api.onLoad({ filter: /.*/, namespace: 'fixture' }, () => ({ contents: `
        export const getWordLyric = id => window.fixtureLyric(id);
        export const getLyric = async () => ({});
        export const getCloudLyric = async () => ({});
        export const getTrackDetail = async () => ({ songs: [] });
      ` }));
      api.onLoad({ filter: /NowPlaying\.vue$/ }, ({ path: file }) => {
        const { template, script, styles } = compiler.parseComponent(fs.readFileSync(file, 'utf8'));
        const result = compiler.compile(template.content);
        if (result.errors.length) throw new Error(result.errors.join('\n'));
        fs.writeFileSync(path.join(temp, 'component.css'), styles.map(s => s.content).join('\n'));
        const render = stripWith(`var __render = { render: function () { ${result.render} }, staticRenderFns: [${result.staticRenderFns.map(code => `function () { ${code} }`).join(',')}] };`);
        return { resolveDir: path.dirname(file), contents:
          `import ${JSON.stringify(path.join(temp, 'component.css'))};\n` +
          script.content.replace('export default {', 'const Component = {') + `
          ${render}
          Component.render = __render.render;
          Component.staticRenderFns = __render.staticRenderFns;
          export default Component;` };
      });
    } }],
  });
  if (process.argv.includes('--bundle-only')) {
    console.log('Fixture compiled; renderer NOT RUN');
    return;
  }
  const electronFixture = path.join(temp, 'run.cjs');
  fs.mkdirSync(path.join(temp, 'profile'));
  fs.writeFileSync(electronFixture, `
    const { app, BrowserWindow, ipcMain } = require('electron');
    app.setPath('userData', ${JSON.stringify(path.join(temp, 'profile'))});
    app.whenReady().then(async () => {
      const window = new BrowserWindow({ width: 1280, height: 780, webPreferences: {
        sandbox: true, contextIsolation: true, nodeIntegration: false,
        preload: ${JSON.stringify(path.join(project, 'src/electron/preload.js'))}
      } });
      ipcMain.handle('select-download-directory', event => {
        if (event.sender !== window.webContents) throw new Error('Unexpected fixture renderer');
        return 'isolated-fixture';
      });
      try {
        await window.loadFile(${JSON.stringify(html)});
        const isolated = await window.webContents.executeJavaScript(\`(async () =>
          typeof require === 'undefined' && typeof process === 'undefined' &&
          typeof window.ariaDesktop?.send === 'undefined' &&
          await window.ariaDesktop?.selectDownloadDirectory() === 'isolated-fixture')()\`);
        if (!isolated) throw new Error('Scoped preload did not provide its capability without Node');
        const screenshot = ${JSON.stringify(screenshot)};
        if (screenshot) {
          const waiting = await window.webContents.executeJavaScript('window.fixtureCaptureReady');
          if (waiting) {
            try {
              const image = await window.capturePage();
              if (image.isEmpty()) throw new Error('Empty renderer fixture screenshot');
              require('node:fs').writeFileSync(screenshot, image.toPNG(), { flag: 'wx' });
            } finally { await window.webContents.executeJavaScript('window.finishFixtureCapture()'); }
          }
        }
        const result = await window.webContents.executeJavaScript('window.fixtureResult');
        if (!result || result.failures.length) throw new Error(JSON.stringify(result));
        console.log('RESULT ' + JSON.stringify(result));
        window.destroy();
        app.exit(0);
      } catch (error) { console.error(error.message); app.exit(1); }
    }).catch(error => { console.error(error.message); app.exit(1); });`);
  const env = { ...process.env };
  delete env.ELECTRON_RUN_AS_NODE;
  const electron = process.env.ARIA_TEST_ELECTRON || require('electron');
  if (!path.isAbsolute(electron)) throw new Error('Specify an absolute ARIA_TEST_ELECTRON path');
  const result = spawnSync(electron, [electronFixture], { env, stdio: 'pipe', encoding: 'utf8', timeout: 45000 });
  const marker = result.stdout?.split(/\r?\n/).find(line => line.startsWith('RESULT '));
  if (result.error || result.status !== 0 || !marker) {
    throw new Error(`Isolated renderer fixture failed (${result.status}): ${result.error || result.stderr || result.stdout}`);
  }
  console.log(marker);
  // Only remove the unique directory created by this test, never an application profile.
  if (path.dirname(temp) === os.tmpdir() && path.basename(temp).startsWith('aria-renderer-test-')) fs.rmSync(temp, { recursive: true });
}
run().catch(error => { console.error(error); process.exitCode = 1; });
