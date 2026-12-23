const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const babel = require('@babel/core');

const read = name => fs.readFileSync(path.resolve(__dirname, '../src/electron', name), 'utf8');
const origin = 'http://localhost:27232';
const exportsObject = {};
vm.runInNewContext(babel.transformSync(read('ipcPolicy.js'), {
  configFile: false, babelrc: false, plugins: ['@babel/plugin-transform-modules-commonjs'],
}).code, { exports: exportsObject, URL, Buffer });
const { authorizeIpc, desktopSettings, guardIpc } = exportsObject;

function fixture() {
  const win = new EventEmitter();
  win.webContents = {};
  win.isDestroyed = () => false;
  return { win, event: { sender: win.webContents, senderFrame: { parent: null, url: `${origin}/#/library` } } };
}

test('the owning top frame at the UI origin is required for desktop requests', () => {
  const { win, event } = fixture();
  const check = source => authorizeIpc(win, origin, 'minimize', source, []);
  assert.equal(check(event), true);
  assert.equal(check({ ...event, sender: {} }), false);
  assert.equal(check({ ...event, senderFrame: null }), false);
  assert.equal(check({ ...event, senderFrame: { ...event.senderFrame, parent: {} } }), false);
  assert.equal(check({ ...event, senderFrame: { ...event.senderFrame, url: 'https://example.invalid/' } }), false);
  assert.equal(check({ ...event, senderFrame: { ...event.senderFrame, url: `${origin}/api` } }), false);
});

test('legitimate desktop actions work; malformed payloads and unknown channels do not', () => {
  const { win, event } = fixture();
  const check = (channel, ...args) => authorizeIpc(win, origin, channel, event, args);
  assert.equal(check('select-download-directory'), true);
  assert.equal(check('select-download-directory', 'fixture-directory'), false);
  assert.equal(check('filesystem:write'), false);
  assert.equal(check('aria-show-warning', 'Playback error'), true);
  assert.equal(check('aria-show-warning', {}), false);
  assert.equal(check('player', { playing: true, likedCurrentTrack: false }), true);
  assert.equal(check('player', { playing: true }), false);
  assert.equal(check('seeked', 42.19), true);
  assert.equal(check('seeked', Infinity), false);
  assert.equal(check('save-osd-lyrics', { track: { name: 'song', ar: [{ name: 'artist' }] }, lyrics: '[00:01]note' }), true);
  assert.equal(check('save-osd-lyrics', { track: { name: 'song', ar: [] }, lyrics: '言'.repeat(400000) }), false);
  assert.equal(check('setProxy', { protocol: 'HTTP', server: '127.0.0.1', port: '8000' }), true);
  assert.equal(check('setProxy', { protocol: 'HTTP', server: '127.0.0.1', port: 65536 }), false);
  assert.equal(check('updateShortcut', { id: 'play', type: 'shortcut', shortcut: 'Control+;' }), true);
  assert.equal(check('updateShortcut', { id: 'play', type: 'name', shortcut: 'Control+P' }), false);
  assert.deepEqual({ ...desktopSettings({ appearance: 'dark', enableGlobalShortcut: false, session: 'test-data' }) },
    { appearance: 'dark', enableGlobalShortcut: false });
});

test('closing a window removes owned send / invoke handlers and rejects stale requests', () => {
  const { win, event } = fixture();
  const ipc = new EventEmitter();
  const handles = new Map();
  ipc.handle = (channel, run) => handles.set(channel, run);
  ipc.removeHandler = channel => handles.delete(channel);
  const bridge = guardIpc(ipc, win, origin);
  let sends = 0;
  bridge.on('minimize', () => sends++);
  bridge.handle('select-download-directory', () => 'user-picked');
  ipc.emit('minimize', { ...event, sender: {} });
  ipc.emit('minimize', event);
  assert.equal(sends, 1);
  assert.equal(handles.get('select-download-directory')(event), 'user-picked');
  assert.throws(() => handles.get('select-download-directory')(event, 'unrequested-path'), /Rejected/);
  win.emit('closed');
  assert.equal(handles.size, 0);
  assert.equal(ipc.listenerCount('minimize'), 0);
});

test('preload exposes named capabilities, never the IPC event or a raw transport', async () => {
  const ipc = new EventEmitter();
  const sent = [];
  ipc.send = (...args) => sent.push(args);
  ipc.invoke = async (...args) => args;
  const bridges = [];
  const run = isMainFrame => vm.runInNewContext(read('preload.js'), {
    require: module => {
      assert.equal(module, 'electron');
      return { contextBridge: { exposeInMainWorld: (...args) => bridges.push(args) }, ipcRenderer: ipc };
    },
    process: { isMainFrame, platform: 'win32' },
  });
  run(false);
  assert.equal(bridges.length, 0);
  run(true);
  const [[name, desktop]] = bridges;
  assert.equal(name, 'ariaDesktop');
  for (const name of ['send', 'invoke', 'on', 'ipcRenderer', 'require', 'process', 'readFile']) assert.equal(desktop[name], undefined);
  assert.equal(desktop.platform, 'win32');
  desktop.minimize();
  assert.deepEqual(sent, [['minimize']]);
  assert.deepEqual(await desktop.selectDownloadDirectory(), ['select-download-directory']);
  const values = [];
  const stop = desktop.onMaximized((...args) => values.push(args));
  ipc.emit('isMaximized', { sender: {} }, true);
  stop();
  ipc.emit('isMaximized', { sender: {} }, false);
  assert.deepEqual(values, [[true]]);
});
