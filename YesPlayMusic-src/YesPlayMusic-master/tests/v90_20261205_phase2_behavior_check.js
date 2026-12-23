const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const babel = require('@babel/core');
const vue = require('vue-template-compiler');
const root = path.resolve(__dirname, '..');
const trust = require('../src/electron/localApiTrust');

function source(file) {
  return fs.readFileSync(path.join(root, file), 'utf8');
}
function loadModule(file, dependencies = {}, globals = {}) {
  const { code } = babel.transformSync(source(file), {
    filename: file, configFile: false, babelrc: false,
    plugins: ['@babel/plugin-transform-modules-commonjs'],
  });
  const sandbox = {
    exports: {}, console, setTimeout, clearTimeout, process, ...globals,
    require(name) {
      if (!(name in dependencies)) throw new Error(`Unexpected module: ${name}`);
      return dependencies[name];
    },
  };
  vm.runInNewContext(code, sandbox, { filename: file });
  return sandbox.exports;
}
function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return { promise, resolve };
}
function json(value) { return JSON.parse(JSON.stringify(value)); }

function serviceFixture(replies, overrides = {}) {
  const child = new EventEmitter();
  const launches = [];
  const probes = [];
  const http = {
    get(url, options, onResponse) {
      probes.push({ url, headers: options.headers });
      const request = new EventEmitter();
      request.destroy = () => {};
      const [statusCode, body] = replies.shift();
      queueMicrotask(() => {
        const response = new EventEmitter();
        response.statusCode = statusCode;
        response.setEncoding = () => {};
        onResponse(response);
        response.emit('data', body);
        response.emit('end');
      });
      return request;
    },
  };
  return {
    child, launches, probes,
    service: loadModule('src/electron/services.js', {
      '@/electron/safeCliColor': { redBright: text => text },
      '../utils/checkAuthToken': {},
      '@neteaseapireborn/api/server': {},
      '../ncmModDef': [],
      './localApiTrust': trust,
      './qaIsolation.cjs': require('../src/electron/qaIsolation.cjs'),
      electron: { app: { getPath: () => '/profile' } },
      fs: { existsSync: () => true, mkdirSync: () => {} },
      path,
      http,
      child_process: { spawn(...args) { launches.push(args); return child; } },
      ...overrides,
    }, { __dirname: '/local/electron' }),
  };
}
const readyHttp = [200, '{"success":true,"data":{"service":"running"}}'];

test('Python startup spawns its own backend before authenticated readiness probes', async () => {
  const { service, child, launches, probes } = serviceFixture([[403, '{}'], readyHttp]);
  const token = trust.createToken();
  let childObserved = false;
  const ready = await service.startNeteaseUrlBackend({
    token,
    onChild(value) {
      assert.equal(value, child);
      assert.equal(probes.length, 0, 'Never adopt an unrelated service on this port');
      childObserved = true;
    },
    isStopping: () => false,
  });
  assert.equal(ready, true);
  assert.equal(childObserved, true);
  assert.equal(launches.length, 1);
  assert.equal(launches[0][2].env.HOST, '127.0.0.1');
  assert.equal(launches[0][2].env.ARIA_LOCAL_SESSION, token);
  assert.equal(probes.length, 2);
  assert.ok(probes.every(probe => probe.headers[trust.AUTH_HEADER] === token));
});

test('shutdown prevents late spawning and connection probes', async () => {
  const stopping = serviceFixture([]);
  const lifecycle = { token: trust.createToken(), onChild: () => assert.fail('Unexpected child'), isStopping: () => true };
  assert.equal(await stopping.service.startNeteaseUrlBackend(lifecycle), false);
  assert.equal(stopping.launches.length, 0);
  assert.equal(stopping.probes.length, 0);
});

test('Node API installs the dispatch guard before reporting readiness on an ephemeral loopback port', async () => {
  const simulatedListener = new EventEmitter();
  simulatedListener.address = () => ({ port: 12345 });
  let calls = 0;
  const provider = req => { assert.equal(req.headers[trust.AUTH_HEADER], undefined); calls++; };
  provider.server = simulatedListener;
  simulatedListener.on('request', provider);
  const { service } = serviceFixture([], {
    '@neteaseapireborn/api/server': { serveNcmApi: async options => {
      assert.equal(options.host, '127.0.0.1');
      assert.equal(options.port, '0');
      return provider;
    } },
  });
  const token = trust.createToken();
  let settled = false;
  const started = service.startNeteaseMusicApi(token).then(listener => { settled = true; return listener; });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(settled, false);
  simulatedListener.emit('listening');
  assert.equal(await started, simulatedListener);
  const headers = { host: '127.0.0.1:12345' };
  const response = { writeHead(status) { assert.equal(status, 403); return this; }, end() {} };
  simulatedListener.emit('request', { method: 'GET', headers }, response);
  assert.equal(calls, 0);
  simulatedListener.emit('request', { method: 'GET', headers: { ...headers, [trust.AUTH_HEADER]: token } }, {});
  assert.equal(calls, 1);
});

function playerFixture({ getTrackDetail, getLyric } = {}) {
  const messages = [];
  const desktop = {
    publishMetadata: data => messages.push(['metadata', data]),
    saveOsdLyrics: async data => messages.push(['save-osd-lyrics', data]),
  };
  const { default: Player } = loadModule('src/utils/Player.js', {
    '@/api/album': {}, '@/api/artist': {}, '@/api/lastfm': {}, '@/api/others': {},
    '@/api/playlist': {}, '@/api/track': { getTrackDetail, getLyric },
    '@/api/neteaseUrl': {}, '@/store': { state: { settings: { enableOsdlyricsSupport: true } } },
    '@/utils/db': {}, '@/utils/platform': { isCreateMpris: true }, howler: {},
    'lodash/shuffle': {}, '@/utils/base64': {}, '@/electron/desktopBridge': { desktop },
  }, { window: {}, process: { env: { IS_ELECTRON: true } } });
  const player = Object.create(Player.prototype);
  player._load = { generation: 0 };
  return { player, messages };
}

test('an old asynchronous track detail cannot replace the most recently selected track', async () => {
  const first = deferred();
  const second = deferred();
  const { player } = playerFixture({ getTrackDetail: id => id === 1 ? first.promise : second.promise });
  player._updateMediaSessionMetaData = () => {};
  player._updateCurrentTrackQualityAvailability = () => {};
  player._getAudioSource = async () => 'https://mock.test/fixture.mp3';
  player._playAudioSource = () => {};
  player._cacheNextTrack = () => {};
  const obsolete = player._replaceCurrentTrack(1, false);
  const current = player._replaceCurrentTrack(2, false);
  second.resolve({ songs: [{ id: 2 }] });
  assert.equal(await current, true);
  first.resolve({ songs: [{ id: 1 }] });
  assert.equal(await obsolete, false);
  assert.equal(player.currentTrackID, 2);
});

test('incoming track metadata stays unpublished until its source is current', async () => {
  const audio = deferred();
  const { player } = playerFixture({ getTrackDetail: async id => ({ songs: [{ id }] }) });
  player._currentTrack = { id: 5 };
  player._getAudioSource = track => track.id === 6 ? audio.promise : Promise.resolve('fixture');
  player._updateCurrentTrackQualityAvailability = () => {};
  const committed = [];
  player._updateMediaSessionMetaData = track => committed.push(track.id);
  player._playAudioSource = () => {};
  player._cacheNextTrack = () => {};
  const obsolete = player._replaceCurrentTrack(6, false);
  await Promise.resolve();
  assert.equal(player.currentTrackID, 5);
  assert.deepEqual(committed, []);
  assert.equal(await player._replaceCurrentTrack(7, false), true);
  audio.resolve('obsolete');
  assert.equal(await obsolete, false);
  assert.deepEqual(committed, [7]);
  assert.equal(player._load.pending, false);
});

test('pinned AppleNowPlaying parser reads exact word timing and falls back to LRC and translation', () => {
  const { parseNativeLyrics, lineAt } = loadModule('src/views/appleNowPlaying/nativeLyrics.js');
  const yrc = parseNativeLyrics({
    yrc: { lyric: '[1000,1000](1000,600,0)one (1600,400,0)two' },
    lrc: { lyric: '[00:01]one two' }, tlyric: { lyric: '[00:01]translation' }, romalrc: { lyric: '[00:01]roman' },
  });
  assert.equal(yrc[0].words[1].time, 1600);
  assert.equal(yrc[0].words[1].duration, 400);
  assert.equal(yrc[0].translation, 'translation');
  assert.equal(yrc[0].roman, 'roman');
  const lrc = parseNativeLyrics({ lrc: { lyric: '[00:01]one\n[00:02]two' } });
  assert.equal(lrc[0].words.length, 0);
  assert.equal(lineAt(lrc, 999), -1);
  assert.equal(lineAt(lrc, 1000), 0);
  assert.equal(lineAt(lrc, 2000), 1);
});

test('OSDLyrics responses are request-bound and cannot publish old track metadata', async () => {
  const oldLyric = deferred();
  const { player, messages } = playerFixture({
    getLyric: id => id === 1 ? oldLyric.promise : Promise.resolve({ lrc: { lyric: 'current' } }),
  });
  const old = player._updateMprisState({ id: 1 }, { title: 'old' });
  player._load.generation++;
  await player._updateMprisState({ id: 2 }, { title: 'new' });
  oldLyric.resolve({ lrc: { lyric: 'obsolete' } });
  await old;
  assert.deepEqual(json(messages), [
    ['save-osd-lyrics', { track: { id: 2 }, lyrics: 'current' }],
    ['metadata', { title: 'new' }],
  ]);
});

test('playback adapter reads the existing clock and calls the existing player without owning a queue', () => {
  const { createPlaybackAdapter } = loadModule('src/utils/playbackAdapter.js');
  const changes = [];
  let seek;
  const player = {
    currentTrack: { id: 7, dt: 12000, name: 'Track' }, progress: 3,
    seek: value => value === null ? 3.24 : (seek = value),
    list: [7, 8], playNextList: [9], current: 0, playbackGeneration: 4,
    playNextFMTrack: () => changes.push('fm'), playNextTrack: () => changes.push('playlist'),
  };
  let disposed = false;
  const adapter = createPlaybackAdapter({ state: { player }, watch: (read, publish) => {
    publish(read());
    return () => { disposed = true; };
  } });
  const stop = adapter.subscribe(state => assert.equal(state.trackId, '7'));
  assert.equal(adapter.getState().positionMs, 3000);
  assert.equal(adapter.getPosition(), 3240);
  assert.equal(adapter.seek(Infinity), false);
  assert.equal(adapter.seek(20000), true);
  assert.equal(seek, 12);
  adapter.getQueue().next.pop();
  assert.deepEqual(player.playNextList, [9]);
  adapter.next();
  player.isPersonalFM = true;
  adapter.next();
  assert.deepEqual(changes, ['playlist', 'fm']);
  stop();
  assert.equal(disposed, true);
});

test('remote login accepts only HTTP(S) URLs and the exact Aria callback origin and path', () => {
  const { webUrl, isLastfm, lastfmCallbackToken } = loadModule('src/electron/navigation.js', {}, { URL, URLSearchParams });
  const origin = 'http://localhost:27232';
  assert.equal(isLastfm(webUrl('https://www.last.fm/api/auth/')), true);
  assert.equal(isLastfm(webUrl('https://last.fm.example.test/api/auth/')), false);
  assert.equal(webUrl('file:///test'), null);
  assert.equal(webUrl('https://user:pass@www.last.fm/'), null);
  assert.equal(lastfmCallbackToken(webUrl(`${origin}/?token=fixture123#/lastfm/callback`), origin), 'fixture123');
  assert.equal(lastfmCallbackToken(webUrl(`${origin}/#/lastfm/callback?token=fixture123`), origin), 'fixture123');
  assert.equal(lastfmCallbackToken(webUrl(`${origin}/other?token=fixture123#/lastfm/callback`), origin), null);
  assert.equal(lastfmCallbackToken(webUrl('https://www.last.fm/?token=fixture123#/lastfm/callback'), origin), null);
});

test('modified Vue templates and affected JavaScript modules parse', () => {
  for (const file of ['src/App.vue', 'src/views/lyrics.vue', 'src/views/settings.vue', 'src/components/Player.vue', 'src/components/RadarBackgroundEffect.vue', 'src/views/appleNowPlaying/NowPlaying.vue']) {
    const sfc = vue.parseComponent(source(file));
    const html = vue.compile(sfc.template.content);
    assert.deepEqual(html.errors, [], file);
    babel.parseSync(sfc.script.content, { filename: file, configFile: false, babelrc: false });
  }
  for (const file of ['src/main.js', 'src/background.js', 'src/electron/services.js',
    'src/electron/mpris.js', 'src/store/index.js', 'src/utils/db.js', 'src/utils/audioCache.js',
    'src/utils/Player.js', 'src/api/track.js']) {
    babel.parseSync(source(file), { filename: file, configFile: false, babelrc: false });
  }
});
