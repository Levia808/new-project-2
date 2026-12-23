// Drives the actual packaged renderer, with an ephemeral loopback-only CDP endpoint.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { spawn } = require('node:child_process');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
throw new Error('BLOCKED: legacy WSLg CDP probe is disabled pending independently verified OS isolation.');
const [profile, output, label, pid] = process.argv.slice(2);
const origin = 'http://localhost:27232';
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function waitFor(probe, name, timeout = 18000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const result = await probe();
    if (result) return result;
    await delay(125);
  }
  throw new Error(`Timed out: ${name}`);
}

function outside(port, pathname, headers = {}) {
  return new Promise((resolve, reject) => {
    const request = http.get({ hostname: '127.0.0.1', port, path: pathname, headers, timeout: 3000 }, response => {
      response.resume();
      resolve(response.statusCode);
    });
    request.on('timeout', () => request.destroy(new Error('Loopback request timed out')));
    request.on('error', reject);
  });
}

async function sampleTree() {
  const entries = (await fs.readdir('/proc')).filter(value => /^\d+$/.test(value));
  const processes = await Promise.all(entries.map(async id => {
    const content = await fs.readFile(`/proc/${id}/status`, 'utf8').catch(() => '');
    return { pid: id, parent: content.match(/^PPid:\s+(\d+)/m)?.[1], name: content.match(/^Name:\s+(\S+)/m)?.[1] };
  }));
  const tree = new Set([pid]);
  do {
    var size = tree.size;
    for (const proc of processes) if (tree.has(proc.parent)) tree.add(proc.pid);
  } while (tree.size > size);
  return Promise.all(processes.filter(proc => tree.has(proc.pid)).map(async proc => {
    const data = await fs.readFile(`/proc/${proc.pid}/smaps_rollup`, 'utf8').catch(() => '');
    const pss = data.match(/^Pss:\s+(\d+) kB/m)?.[1];
    const args = (await fs.readFile(`/proc/${proc.pid}/cmdline`, 'utf8').catch(() => '')).split('\0');
    const kind = args.find(arg => arg.startsWith('--type='))?.slice(7) ?? (args[0]?.includes('python') ? 'python' : 'main/launcher');
    return { ...proc, kind, pssKiB: pss === undefined ? null : Number(pss) };
  }));
}

async function verifyDeviceOutput(evaluate) {
  const [fixtureDir, recorder, sink] = [process.env.ARIA_AUDIO_FIXTURES, process.env.ARIA_PAREC, process.env.PULSE_SINK];
  assert.ok(recorder && /^aria_phase5_[a-zA-Z0-9]+$/.test(sink));
  const summary = [];
  async function record(name, hz) {
    const wave = await new Promise((resolve, reject) => {
      const process = spawn(recorder, ['--raw', '--device', `${sink}.monitor`, '--rate=48000', '--channels=1', '--format=s16le', '--latency-msec=50']);
      const chunks = [];
      let bytes = 0;
      const timer = setTimeout(() => { process.kill(); reject(new Error(`PulseAudio monitor stalled: ${name}`)); }, 3200);
      process.on('error', reject);
      process.on('close', () => {
        clearTimeout(timer);
        if (bytes >= 38400) resolve(Buffer.concat(chunks).subarray(0, 38400));
        else reject(new Error(`PulseAudio monitor returned only ${bytes} bytes: ${name}`));
      });
      process.stdout.on('data', chunk => {
        chunks.push(chunk);
        bytes += chunk.length;
        if (bytes >= 38400) process.kill();
      });
      process.stderr.on('data', text => console.error(String(text).trim()));
    });
    await fs.writeFile(path.join(output, `${label}-${name}.s16le`), wave);
    let power = 0, sine = 0, cosine = 0;
    // Last quarter second, excluding monitor startup. Tone power identifies the actual fixture.
    const count = 12000;
    for (let i = 0; i < count; ++i) {
      const sample = wave.readInt16LE((7200 + i) * 2);
      const angle = 2 * Math.PI * hz * i / 48000;
      power += sample * sample;
      sine += sample * Math.sin(angle);
      cosine += sample * Math.cos(angle);
    }
    const rms = Math.sqrt(power / count);
    const toneFraction = power === 0 ? 0 : 2 * (sine ** 2 + cosine ** 2) / (count * power);
    summary.push({ name, expectedHz: hz || null, rms, toneFraction });
    await fs.writeFile(path.join(output, `${label}-audio.json`), JSON.stringify({ sampleRate: 48000, channels: 1, sampleFormat: 's16le', framesPerCapture: 19200, summary }, null, 2) + '\n');
    if (hz) assert.ok(rms > 60 && toneFraction > 0.60, `${name}: expected ${hz} Hz on dedicated PulseAudio monitor, got RMS ${rms}, tone fraction ${toneFraction}`);
    else assert.ok(rms < 20, `${name}: expected silence, got RMS ${rms}`);
  }
  await record('idle', 0);
  const fixtures = [
    ['tone-440.mp3', 'audio/mpeg', 440, '7e95aa1da13630fafe52ea78676fde492ba1a8d2979c9f9e58c750bf4291d9f8'],
    ['tone-554.flac', 'audio/flac', 554, '4ae869fc890f2742da29aa074919b1f0544f73dd212ea4416e4a794f87b3e00d'],
    ['tone-659.m4a', 'audio/mp4', 659, 'a33c45913c6e9a50473051188a56b49acd7cc4710c83c89c0a69ceeb7c6c20bd'],
  ];
  for (const [filename, mime, hz, expectedHash] of fixtures) {
    const blob = await fs.readFile(path.join(fixtureDir, filename));
    assert.equal(createHash('sha256').update(blob).digest('hex'), expectedHash);
    await evaluate(`(() => {
      const player = document.querySelector('#app').__vue__.$store.state.player;
      player.volume = 0.5;
      player._playAudioSource(new Blob([Uint8Array.from(atob('${blob.toString('base64')}'), c => c.charCodeAt(0))], { type: '${mime}' }));
    })()`);
    await delay(400);
    await record(`play-${hz}`, hz);
    if (hz === 440) {
      await evaluate(`document.querySelector('#app').__vue__.$store.state.player.pause()`);
      await delay(500);
      await record('paused', 0);
      await evaluate(`document.querySelector('#app').__vue__.$store.state.player.play()`);
      await delay(400);
      await record('resumed', hz);
    }
  }
  console.log('PASS: packaged Player/Howler fixture output captured on isolated PulseAudio monitor (MP3/FLAC/AAC, pause/resume and source replacement)');
}

async function run() {
  const start = Date.now();
  const port = await waitFor(async () => {
    try { process.kill(Number(pid), 0); } catch { throw new Error('Packaged application exited before debugging became available'); }
    const text = await fs.readFile(path.join(profile, 'DevToolsActivePort'), 'utf8').catch(() => '');
    return text.match(/^(\d+)\n/)?.[1];
  }, 'isolated DevTools socket');
  const endpoint = `http://127.0.0.1:${port}`;
  const target = await waitFor(async () => {
    const result = await fetch(`${endpoint}/json/list`, { signal: AbortSignal.timeout(3000) });
    return (await result.json()).find(item => item.type === 'page' && item.url.startsWith(origin + '/'));
  }, 'window at Aria origin');
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  const artwork = 'https://artwork.example.test/aria-fixture.svg';
  let id = 0;
  const pending = new Map();
  let fixtureError;
  socket.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    const callback = pending.get(message.id);
    if (callback) callback(message);
    if (message.method === 'Fetch.requestPaused') {
      const { requestId, request } = message.params;
      const url = new URL(request.url);
      const reply = url.searchParams.get('id') === '10000000' && url.pathname === '/api/lyric/new';
      const cover = url.href.startsWith(artwork + '?');
      const lyric = {
        code: 200,
        yrc: { lyric: '[0,2000](0,900,0)Aria (900,1100,0)fixture\n[2000,4000](2000,1600,0)Local (3600,2400,0)lyrics' },
        tlyric: { lyric: '[00:00.000]本地测试歌词\n[00:02.000]无需真实账号' },
        romalrc: { lyric: '[00:00.000]LOCAL FIXTURE' },
      };
      const task = reply ? cdp('Fetch.fulfillRequest', {
        requestId, responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
        body: Buffer.from(JSON.stringify(lyric)).toString('base64'),
      }) : cover ? cdp('Fetch.fulfillRequest', {
        requestId, responseCode: 200,
        responseHeaders: [
          { name: 'Content-Type', value: 'image/svg+xml' },
          { name: 'Access-Control-Allow-Origin', value: origin },
        ],
        body: Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512"><rect width="512" height="512" fill="#16336b"/><circle cx="250" cy="220" r="160" fill="#fc7659"/><path d="M0 410L512 285V512H0Z" fill="#8ad3ad"/></svg>').toString('base64'),
      }) : cdp('Fetch.continueRequest', { requestId });
      task.catch(error => { fixtureError = error; });
    }
  });
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', () => reject(new Error('CDP connection failed')), { once: true });
  });
  function cdp(method, params = {}) {
    return new Promise((resolve, reject) => {
      const key = ++id;
      const timer = setTimeout(() => { pending.delete(key); reject(new Error(`CDP timed out: ${method}`)); }, 8000);
      pending.set(key, message => {
        clearTimeout(timer);
        pending.delete(key);
        if (message.error) reject(new Error(`${method}: ${message.error.message}`));
        else resolve(message.result);
      });
      socket.send(JSON.stringify({ id: key, method, params }));
    });
  }
  async function evaluate(expression) {
    const result = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
    return result.result.value;
  }
  async function screenshot(name) {
    const { data } = await cdp('Page.captureScreenshot', { format: 'png' });
    assert.ok(data.length > 2048);
    await fs.writeFile(path.join(output, `${label}-${name}.png`), Buffer.from(data, 'base64'));
  }
  try {
    await waitFor(() => evaluate(`!!document.querySelector('#app main') && typeof ariaDesktop?.minimize === 'function'`), 'Vue and scoped preload');
    assert.equal(await evaluate(`typeof require === 'undefined' && typeof process === 'undefined' && typeof ariaDesktop.send === 'undefined'`), true);
    console.log(`PASS: packaged GUI and scoped preload (probe elapsed ${Date.now() - start} ms; not a cold-start benchmark)`);
    await screenshot('home');
    const idle = await sampleTree();
    const backend = await waitFor(async () => {
      const status = await evaluate(`fetch('/backend/health').then(r => r.status)`);
      return status === 503 ? null : status;
    }, 'owned bundled Python ready');
    assert.equal(backend, 200);
    console.log('PASS: renderer reached authenticated bundled Python health');
    assert.equal(await evaluate(`fetch('/api/__aria_packaging_probe__').then(r => r.status)`), 404);
    assert.equal(await outside(27232, '/api/__aria_packaging_probe__', { Host: 'localhost:27232' }), 403);
    assert.equal(await outside(27232, '/backend/health', { Host: 'localhost:27232' }), 403);
    assert.equal(await outside(27232, '/backend/health', { Host: 'localhost:27232', Origin: 'https://invalid.example', 'X-Aria-Local-Session': '0'.repeat(64) }), 403);
    assert.equal(await outside(27232, '/backend/health', { Host: 'wrong.invalid' }), 400);
    assert.equal(await outside(51230, '/health'), 403);
    console.log('PASS: authorized Node route resolved without provider traffic; external unauthenticated and invalid Host requests rejected');
    await evaluate(`new Promise((resolve, reject) => {
      const req = indexedDB.open('aria-phase5-smoke', 1);
      req.onupgradeneeded = () => req.result.createObjectStore('probe');
      req.onerror = () => reject(req.error);
      req.onsuccess = () => {
        const db = req.result;
        const tx = db.transaction('probe', 'readwrite');
        tx.onerror = () => reject(tx.error);
        tx.objectStore('probe').put('fixture', 'key');
        const value = tx.objectStore('probe').get('key');
        tx.oncomplete = () => { db.close(); if (value.result === 'fixture') resolve(true); else reject(new Error('IndexedDB value mismatch')); };
      };
    })`);
    console.log('PASS: isolated IndexedDB write/read');
    const policy = await evaluate(`fetch('/').then(r => r.headers.get('content-security-policy'))`);
    assert.match(policy, /(?:^|; )script-src 'self'(?:;|$)/);
    assert.match(policy, /(?:^|; )worker-src 'self' blob:(?:;|$)/);
    assert.equal(await evaluate(`new Promise((resolve, reject) => {
      const url = URL.createObjectURL(new Blob(['postMessage("local-worker-ok")'], {type:'text/javascript'}));
      const worker = new Worker(url);
      const finish = () => { worker.terminate(); URL.revokeObjectURL(url); };
      worker.onmessage = event => { finish(); resolve(event.data); };
      worker.onerror = () => { finish(); reject(new Error('Bundled blob worker policy failed')); };
    })`), 'local-worker-ok');
    console.log('PASS: production CSP still limits scripts to self and allows the bundled local Blob worker');
    await cdp('Fetch.enable', { patterns: [{ urlPattern: `${origin}/api/lyric/new?*` }, { urlPattern: `${artwork}?*` }] });
    assert.equal(await evaluate(`(() => {
      const player = document.querySelector('#app').__vue__?.$store?.state.player;
      if (!player) return false;
      player._currentTrack = { id: 10000000, name: 'Aria local fixture', dt: 60000, ar: [{ name: 'Offline smoke' }], al: { name: 'Test', picUrl: ${JSON.stringify(artwork)} } };
      player._enabled = true;
      player.list = [10000000];
      player.current = 0;
      return true;
    })()`), true);
    await waitFor(() => evaluate(`(() => {
      const button = document.querySelector('.player .playing img[role="button"]');
      if (!button) return false;
      button.click(); return true;
    })()`), 'packaged play bar');
    await waitFor(() => evaluate(`document.querySelector('#apple-now-playing-page .apple-now-playing-title')?.textContent === 'Aria local fixture'`), 'packaged AppleNowPlaying');
    await waitFor(() => evaluate(`document.querySelector('.anp-word')?.textContent.trim() === 'Aria' && document.querySelector('.anp-line small')?.textContent === '本地测试歌词'`), 'synthetic word timing and translated lyric');
    if (fixtureError) throw fixtureError;
    await waitFor(() => evaluate(`(() => {
      const image = document.querySelector('.apple-now-playing-cover img');
      const fluid = document.querySelector('canvas.anp-fluid');
      if (!image?.naturalWidth || !fluid?.width) return false;
      const probe = document.createElement('canvas').getContext('2d');
      probe.drawImage(image, 0, 0, 1, 1);
      return probe.getImageData(0, 0, 1, 1).data[3] > 0 && fluid.getContext('2d').getImageData(0, 0, 1, 1).data[3] > 0;
    })()`), 'explicit-origin CORS cover pixels and painted fluid canvas');
    await waitFor(() => evaluate(`Math.abs(document.querySelector('#apple-now-playing-page').getBoundingClientRect().top) < 1`), 'page entrance transition finished');
    await screenshot('now-playing');
    await screenshot('now-playing-lyrics');
    await evaluate(`document.querySelector('.anp-toolbar [aria-label="播放队列"]').click()`);
    await waitFor(() => evaluate(`!!document.querySelector('.anp-queue .anp-queue-track')`), 'queue backed by current Player list');
    await screenshot('now-playing-queue');
    await evaluate(`document.querySelector('.anp-toolbar [aria-label="播放队列"]').click()`);
    await cdp('Emulation.setDeviceMetricsOverride', { width: 650, height: 750, deviceScaleFactor: 1, mobile: false });
    await waitFor(() => evaluate('matchMedia("(max-width: 730px)").matches'), 'responsive narrow layout');
    await screenshot('now-playing-narrow');
    await cdp('Emulation.clearDeviceMetricsOverride');
    console.log('PASS: explicit-origin CORS cover Canvas, synthetic YRC/translation, Player queue and responsive viewport');
    const nowPlaying = await sampleTree();
    if (process.env.ARIA_AUDIO_FIXTURES) await verifyDeviceOutput(evaluate);
    await fs.writeFile(path.join(output, `${label}-pss.json`), JSON.stringify({ idle, nowPlaying, scope: 'single WSLg sample, paused synthetic metadata only; null indicates unreadable PSS' }, null, 2) + '\n');
    await evaluate(`document.querySelector('#apple-now-playing-page .anp-toolbar button').click()`);
    await waitFor(() => evaluate(`!document.querySelector('#apple-now-playing-page')`), 'AppleNowPlaying unmount');
    console.log('PASS: packaged AppleNowPlaying opened, rendered fixture metadata, then closed (not upstream visual parity)');
  } finally {
    if (socket.readyState === WebSocket.OPEN) {
      // The supervisor owns this disposable process; never mutate persisted UI settings.
      socket.close();
    }
  }
}

const deadline = setTimeout(() => { console.error('Packaged renderer probe exceeded total time limit'); process.exit(1); }, 65000);
run().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => clearTimeout(deadline));
