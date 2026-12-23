'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { once } = require('node:events');
const test = require('node:test');

const projectRoot = path.resolve(__dirname, '..');
const apiRoot = path.join(projectRoot, 'node_modules/@neteaseapireborn/api');
const requestPath = path.join(apiRoot, 'util/request.js');
const patchMarker = '// Aria patch: select tunnel by target and proxy protocols';

function runApiRequest(proxy, tempRoot) {
  const childSource = String.raw`
    const dns = require('node:dns');
    const originalLookup = dns.lookup;
    dns.lookup = function (hostname, options, callback) {
      if (typeof options === 'function') { callback = options; options = {}; }
      if (hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1') {
        return originalLookup.call(this, hostname, options, callback);
      }
      const error = Object.assign(new Error('blocked by local proxy test'), { code: 'EAI_AGAIN' });
      process.nextTick(callback, error);
    };
    const createRequest = require(${JSON.stringify(requestPath)});
    createRequest('/api/proxy-regression-test', {}, {
      crypto: 'api', cookie: {}, headers: {}, proxy: process.env.ARIA_TEST_PROXY, timeout: 1200,
    }).then((result) => {
      process.stdout.write(JSON.stringify({ status: result.status, code: result.body && result.body.code }));
    }).catch((result) => {
      process.stdout.write(JSON.stringify({ status: result && result.status, code: result && result.body && result.body.code }));
    });
  `;

  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, ['-e', childSource], {
      cwd: projectRoot,
      env: {
        ...process.env,
        TMPDIR: tempRoot,
        TMP: tempRoot,
        TEMP: tempRoot,
        ARIA_TEST_PROXY: proxy,
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = '';
    let stderr = '';
    child.stdout.setEncoding('utf8').on('data', chunk => { stdout += chunk; });
    child.stderr.setEncoding('utf8').on('data', chunk => { stderr += chunk; });
    const timer = setTimeout(() => child.kill(), 5000);
    child.once('error', error => { clearTimeout(timer); reject(error); });
    child.once('close', code => {
      clearTimeout(timer);
      if (code !== 0) return reject(new Error(`API test child exited ${code}: ${stderr}`));
      const match = stdout.match(/\{"status":\d+,"code":\d+\}/);
      if (!match) return reject(new Error(`API test returned no result (stderr: ${stderr})`));
      resolve({ result: JSON.parse(match[0]), stdout, stderr });
    });
  });
}

test('Node music API sends HTTPS targets through HTTP CONNECT on port 443', async () => {
  assert.ok(fs.readFileSync(requestPath, 'utf8').includes(patchMarker), 'build must apply the pinned dependency patch first');
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-node-proxy-test-'));
  fs.writeFileSync(path.join(tempRoot, 'anonymous_token'), 'synthetic-test-token');
  const connectRequests = [];
  const server = http.createServer();
  server.on('connect', (request, socket) => {
    connectRequests.push({ authority: request.url, auth: request.headers['proxy-authorization'] });
    socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n');
  });

  try {
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const address = server.address();
    const proxy = `http://synthetic-user:synthetic-secret@127.0.0.1:${address.port}`;
    const { result, stdout, stderr } = await runApiRequest(proxy, tempRoot);

    assert.equal(connectRequests.length, 1, 'the request must use exactly one local proxy connection');
    assert.equal(connectRequests[0].authority, 'interface.music.163.com:443');
    assert.equal(connectRequests[0].auth, `Basic ${Buffer.from('synthetic-user:synthetic-secret').toString('base64')}`);
    assert.equal(result.status, 502, 'the fixture rejects CONNECT intentionally; direct DNS is blocked');
    assert.doesNotMatch(stdout + stderr, /synthetic-user|synthetic-secret|c3ludGhldGljLXVzZXI6c3ludGhldGljLXNlY3JldA==/);
  } finally {
    server.closeAllConnections();
    server.close();
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
});

test('invalid configured proxies fail closed without direct DNS or proxy fallback', async () => {
  assert.ok(fs.readFileSync(requestPath, 'utf8').includes(patchMarker), 'build must apply the pinned dependency patch first');
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-node-proxy-test-'));
  fs.writeFileSync(path.join(tempRoot, 'anonymous_token'), 'synthetic-test-token');
  const proxyConnections = [];
  const server = http.createServer();
  server.on('connect', (_request, socket) => {
    proxyConnections.push(true);
    socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n');
  });

  try {
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const address = server.address();
    const { result, stdout, stderr } = await runApiRequest(`file://127.0.0.1:${address.port}`, tempRoot);

    assert.deepEqual(proxyConnections, []);
    assert.equal(result.status, 502);
    assert.doesNotMatch(stdout + stderr, /127\.0\.0\.1:\d+/);
  } finally {
    server.closeAllConnections();
    server.close();
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
});
