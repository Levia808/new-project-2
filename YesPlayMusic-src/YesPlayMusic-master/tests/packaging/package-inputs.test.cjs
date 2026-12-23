'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {
  validateAppBundle,
  validateBackendTree,
  validatePackagedTree,
  verifyManifestText,
  verifyBackendParity,
} = require('../../scripts/check-package-inputs.cjs');

const appFiles = [
  '1.js', 'preload.js', 'background.js', 'background.js.LICENSE.txt', 'favicon.ico',
  'index.html', 'manifest.json', 'robots.txt', 'service-worker.js',
  '_redirects', 'package.json', 'LICENSE',
];
const appAssets = [
  'css/app.css', 'fonts/app.woff2', 'img/icon.png', 'js/app.js',
  'node_modules/example/index.js',
];
const backendFiles = [
  'main.py', 'qa_path_guard.py', 'music_api.py', 'music_downloader.py',
  'qr_login.py', 'requirements.txt', 'LICENSE',
  'templates/index.html',
  'tools/v1_20260623_auto_cookie_login.py',
  'tools/parse_self_check.py',
  'tools/allow-python-outbound.ps1',
];

function createOwnedTemp(prefix) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  fs.writeFileSync(path.join(root, '.aria-owned-test-temp'), path.basename(root), { flag: 'wx' });
  return root;
}

function cleanupFixture(root, prefix) {
  const absolute = path.resolve(root);
  const temp = path.resolve(os.tmpdir());
  const marker = path.join(absolute, '.aria-owned-test-temp');
  const relative = path.relative(temp, absolute);
  assert.ok(path.basename(absolute).startsWith(prefix));
  assert.notEqual(absolute, temp);
  assert.notEqual(relative, '..');
  assert.equal(relative.startsWith(`..${path.sep}`), false);
  assert.equal(fs.lstatSync(absolute).isSymbolicLink(), false);
  assert.equal(fs.lstatSync(marker).isSymbolicLink(), false);
  assert.equal(fs.readFileSync(marker, 'utf8'), path.basename(absolute));
  fs.rmSync(absolute, { recursive: true, force: false });
}

function createFixture(base, files) {
  fs.mkdirSync(base, { recursive: true });
  for (const relative of files) {
    const target = path.join(base, relative);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, 'synthetic test data\n');
  }
}

function createApp(root) {
  const app = path.join(root, 'app');
  createFixture(app, [...appFiles, ...appAssets]);
  return app;
}

function createBackend(root) {
  const backend = path.join(root, 'backend');
  createFixture(backend, [...backendFiles, '.venv/bin/python3']);
  return backend;
}

test('accepts allowlisted synthetic app and backend inputs', () => {
  const root = createOwnedTemp('aria-package-allowlist-');
  try {
    const app = createApp(root);
    const backend = createBackend(root);
    assert.equal(validateAppBundle(app).fileCount, appFiles.length + appAssets.length);
    assert.equal(validateBackendTree(backend).fileCount, backendFiles.length + 1);
  } finally {
    cleanupFixture(root, 'aria-package-allowlist-');
  }
});

test('verifies exact source-to-staging backend file parity', () => {
  const root = createOwnedTemp('aria-package-backend-parity-');
  try {
    const source = path.join(root, 'source');
    const staged = path.join(root, 'staged');
    createFixture(source, backendFiles);
    createFixture(staged, [...backendFiles, '.venv/bin/python3']);
    assert.equal(verifyBackendParity(source, staged).fileCount, backendFiles.length);
    fs.writeFileSync(path.join(staged, 'music_downloader.py'), 'stale synthetic downloader\n');
    assert.throws(() => verifyBackendParity(source, staged), /source\/staged backend hash mismatch: music_downloader.py/);
  } finally {
    cleanupFixture(root, 'aria-package-backend-parity-');
  }
});
test('rejects synthetic credential, history, and runtime paths', () => {
  const root = createOwnedTemp('aria-package-denylist-');
  try {
    const app = createApp(root);
    fs.writeFileSync(path.join(app, 'cookie.txt'), 'synthetic-only');
    assert.throws(() => validateAppBundle(app), /Package input security check failed/);
    assert.throws(() => verifyManifestText('resources/Netease_url-main/runtime/config/cookie.txt'), /Package input security check failed/);
    assert.throws(() => verifyManifestText('resources/Netease_url-main/download_history.json'), /Package input security check failed/);
  } finally {
    cleanupFixture(root, 'aria-package-denylist-');
  }
});

test('rejects symlink escape paths when the host permits fixture links', t => {
  const root = createOwnedTemp('aria-package-symlink-');
  try {
    const app = createApp(root);
    const outside = path.join(root, 'synthetic-outside.txt');
    fs.writeFileSync(outside, 'synthetic only');
    const link = path.join(app, 'escape.txt');
    try {
      fs.symlinkSync(outside, link, 'file');
    } catch (error) {
      if (['EPERM', 'EACCES', 'ENOTSUP'].includes(error.code)) {
        t.skip('host policy does not allow creating a synthetic symlink fixture');
        return;
      }
      throw error;
    }
    assert.throws(() => validateAppBundle(app), /symbolic link|reparse point/);
  } finally {
    cleanupFixture(root, 'aria-package-symlink-');
  }
});

test('rejects unexpected backend state and verifies packaged-tree checks', () => {
  const root = createOwnedTemp('aria-package-backend-');
  try {
    const backend = createBackend(root);
    fs.writeFileSync(path.join(backend, 'runtime-config.json'), 'synthetic-only');
    assert.throws(() => validateBackendTree(backend), /unapproved backend input/);

    const packaged = path.join(root, 'packaged');
    const resources = path.join(packaged, 'resources');
    const appOut = path.join(resources, 'app');
    const backendOut = path.join(resources, 'Netease_url-main');
    createFixture(appOut, [...appFiles, ...appAssets]);
    createFixture(backendOut, [...backendFiles, '.venv/bin/python3']);
    assert.equal(validatePackagedTree(resources).status, 'PASS');
    createFixture(backendOut, ['runtime/config/download_history.json']);
    assert.throws(() => validatePackagedTree(resources), /Package input security check failed/);
  } finally {
    cleanupFixture(root, 'aria-package-backend-');
  }
});
