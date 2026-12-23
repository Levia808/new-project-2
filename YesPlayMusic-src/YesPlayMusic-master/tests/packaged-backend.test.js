const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const babel = require('@babel/core');

const source = fs.readFileSync(path.join(__dirname, '../src/electron/services.js'), 'utf8');
const { code } = babel.transformSync(source, {
  babelrc: false,
  configFile: false,
  plugins: ['@babel/plugin-transform-modules-commonjs'],
});

const resourcesPath = '/installed/resources';
const bundled = path.posix.join(resourcesPath, 'Netease_url-main');
const override = '/developer/backend';

function loadResolver({ packaged, files, windows = false }) {
  const exports = {};
  const flavor = windows ? path.win32 : path.posix;
  vm.runInNewContext(`${code}\nexports.resolve = resolveNeteaseUrlBackendDir; exports.python = resolveNeteaseUrlPython;`, {
    exports,
    __dirname: '/source',
    process: { env: { NETEASE_URL_BACKEND_DIR: override }, resourcesPath, cwd: () => '/working' },
    require(name) {
      if (name === 'path') return flavor;
      if (name === 'fs') return { existsSync: name => files.includes(name) };
      if (name === 'electron') return { app: { isPackaged: packaged } };
      return {};
    },
  });
  return exports;
}

test('packaged backend resolves the native portable Python layout', () => {
  for (const [platform, flavor, pythonRelative] of [
    ['linux', path.posix, '.venv/bin/python3'],
    ['win32', path.win32, '.venv/python.exe'],
    ['win32', path.win32, '.venv/Scripts/python.exe'],
  ]) {
    const root = flavor.normalize(bundled);
    const python = flavor.join(root, pythonRelative);
    const resolver = loadResolver({ packaged: true, files: [flavor.join(root, 'main.py'), python], windows: platform === 'win32' });
    assert.equal(resolver.resolve(), root);
    assert.equal(resolver.python(root), python);
  }
});

test('an incomplete installed runtime cannot silently fall back to a development backend', () => {
  const fixtures = [bundled + '/main.py', override + '/main.py', override + '/.venv/bin/python3'];
  assert.equal(loadResolver({ packaged: true, files: fixtures }).resolve(), undefined);
  assert.equal(loadResolver({ packaged: false, files: fixtures }).resolve(), override);
});
