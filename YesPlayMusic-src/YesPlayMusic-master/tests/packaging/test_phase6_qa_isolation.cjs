'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { assertNoSymlinkComponents, backendEnvironment, configureQaIsolation, deriveQaLayout } = require('../../src/electron/qaIsolation.cjs');

function qaEnvironment(root, runId = 'phase6a-test-0001') {
  const env = { ARIA_QA_MODE: '1', ARIA_QA_RUN_ID: runId, ARIA_QA_ROOT: root };
  for (const [key, child] of Object.entries({
    HOME: 'home', XDG_CONFIG_HOME: 'config', XDG_DATA_HOME: 'data',
    XDG_CACHE_HOME: 'cache', XDG_STATE_HOME: 'state', XDG_RUNTIME_DIR: 'runtime', TMPDIR: 'temp',
  })) env[key] = path.join(root, child);
  return env;
}

test('derives only the fixed per-run QA layout', () => {
  const root = path.resolve(os.tmpdir(), 'aria-qa', 'phase6a-test-0001');
  const layout = deriveQaLayout(qaEnvironment(root));
  assert.equal(layout.directories.userData, path.join(root, 'electron-user-data'));
  assert.equal(layout.directories.sessionData, path.join(root, 'electron-session-data'));
  assert.equal(layout.directories.providerRuntime, path.join(root, 'provider-runtime-data'));
});

test('rejects missing XDG state/runtime paths and path aliases', () => {
  const root = path.resolve(os.tmpdir(), 'aria-qa', 'phase6a-test-0001');
  const env = qaEnvironment(root);
  delete env.XDG_STATE_HOME;
  assert.throws(() => deriveQaLayout(env), /XDG_STATE_HOME/);
  const escaped = qaEnvironment(root);
  escaped.XDG_CONFIG_HOME = path.join(root, '..', 'production-config');
  assert.throws(() => deriveQaLayout(escaped), /XDG_CONFIG_HOME/);
});

test('rejects dot-segment/non-normalized roots', () => {
  const root = path.resolve(os.tmpdir(), 'aria-qa', 'phase6a-test-0001');
  const env = qaEnvironment(`${root}${path.sep}..${path.sep}phase6a-test-0001`);
  assert.throws(() => deriveQaLayout(env), /normalized/);
});

test('rejects symlinks in existing QA path components', t => {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-qa-link-'));
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-qa-outside-'));
  const link = path.join(base, 'escape');
  try {
    fs.symlinkSync(outside, link, process.platform === 'win32' ? 'junction' : 'dir');
  } catch (error) {
    fs.rmSync(base, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
    if (['EPERM', 'EACCES', 'ENOTSUP'].includes(error.code)) return t.skip(`symlink creation unavailable: ${error.code}`);
    throw error;
  }
  assert.throws(() => assertNoSymlinkComponents(path.join(link, 'nested')), /symbolic link/);
  fs.rmSync(base, { recursive: true, force: true });
  fs.rmSync(outside, { recursive: true, force: true });
});

test('filters inherited host settings and credentials from the QA Python process', () => {
  const filtered = backendEnvironment({
    ARIA_QA_MODE: '1', ARIA_QA_ROOT: '/qa/run-12345678', ARIA_QA_RUN_ID: 'run-12345678',
    HOME: '/qa/run-12345678/home', DISPLAY: ':99', PATH: '/usr/bin',
    COOKIE_FILE: '/host/profile/cookie.txt', HTTP_PROXY: 'http://host-proxy',
    USERPROFILE: 'C:\\Users\\production', NETEASE_URL_PORT: '51230',
  });
  assert.equal(filtered.HOME, '/qa/run-12345678/home');
  assert.equal(filtered.DISPLAY, ':99');
  assert.equal(filtered.NETEASE_URL_PORT, '51230');
  assert.equal('COOKIE_FILE' in filtered, false);
  assert.equal('HTTP_PROXY' in filtered, false);
  assert.equal('USERPROFILE' in filtered, false);
});

test('enables only the fixed QA HTTPS proxy on explicit opt-in', () => {
  const qa = {
    ARIA_QA_MODE: '1', ARIA_QA_ALLOW_HTTPS_EGRESS: '1',
    HTTPS_PROXY: 'http://host-proxy', https_proxy: 'http://other-host-proxy',
    HTTP_PROXY: 'http://host-proxy', ALL_PROXY: 'http://host-proxy',
    NO_PROXY: '*', no_proxy: '*', COOKIE_FILE: '/host/private',
  };
  assert.deepEqual(backendEnvironment(qa), {
    ARIA_QA_MODE: '1',
    HTTPS_PROXY: 'http://172.31.247.1:3128',
    NO_PROXY: '127.0.0.1,localhost',
  });
  assert.deepEqual(backendEnvironment({ ...qa, ARIA_QA_ALLOW_HTTPS_EGRESS: '0' }), {
    ARIA_QA_MODE: '1',
  });
  assert.deepEqual(backendEnvironment({ HTTPS_PROXY: 'http://user-proxy' }), {
    HTTPS_PROXY: 'http://user-proxy',
  });
});

test('configures every private Electron path inside the owned QA root', { skip: typeof process.getuid !== 'function' }, () => {
  const parent = fs.mkdtempSync(path.join(os.tmpdir(), 'phase6-qa-config-'));
  const runId = path.basename(parent);
  const root = path.join(parent, runId);
  fs.mkdirSync(root, { mode: 0o700 });
  fs.chmodSync(root, 0o700);
  const env = qaEnvironment(root, runId);
  fs.writeFileSync(path.join(root, '.aria-qa-run'), JSON.stringify({ schema: 1, runId }), { mode: 0o600 });
  fs.chmodSync(path.join(root, '.aria-qa-run'), 0o600);
  const paths = {};
  const app = {
    isReady: () => false,
    setPath: (name, value) => { paths[name] = value; },
    getPath: name => paths[name],
    setAppLogsPath: value => { paths.appLogs = value; },
  };
  try {
    const result = configureQaIsolation(app, env, 'linux');
    assert.equal(result.enabled, true);
    for (const directory of [result.userData, result.sessionData, result.providerRuntime, paths.appLogs]) {
      assert.ok(directory.startsWith(`${root}${path.sep}`));
      assert.equal(fs.statSync(directory).uid, process.getuid());
      assert.equal(fs.statSync(directory).mode & 0o077, 0);
    }
    assert.equal(paths.userData, result.userData);
    assert.equal(paths.sessionData, result.sessionData);
  } finally {
    fs.rmSync(parent, { recursive: true, force: true });
  }
});
test('rejects an unrecognized QA mode rather than falling through to production', () => {
  const app = { setPath() { assert.fail('invalid QA mode must stop before configuring Electron'); } };
  assert.throws(() => configureQaIsolation(app, { ARIA_QA_MODE: 'true' }), /exactly 1/);
});
test('does not change paths in production and rejects QA mode off Linux', () => {
  const app = { setPath() { assert.fail('production launch must not set test paths'); } };
  assert.deepEqual(configureQaIsolation(app, {}), { enabled: false });
  const env = qaEnvironment(path.resolve(os.tmpdir(), 'aria-qa', 'phase6a-test-0001'));
  assert.throws(() => configureQaIsolation(app, env, 'win32'), /isolated Linux QA runtime/);
});
