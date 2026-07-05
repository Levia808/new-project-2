const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const pkg = JSON.parse(read('package.json'));
const scripts = pkg.scripts || {};

for (const name of [
  'electron:build',
  'electron:build-all',
  'electron:build-mac',
  'electron:build-win',
  'electron:build-linux',
]) {
  assert(
    scripts[name]?.startsWith('npm run netease-url:prepare-backend && '),
    `${name} must prepare the Netease URL backend before building`
  );
}

assert(
  scripts['netease-url:prepare-backend'] ===
    'node scripts/v1_20260627_prepare_netease_url_backend.js',
  'netease-url:prepare-backend script must point to the versioned packager'
);

const vueConfig = read('vue.config.js');
assert(vueConfig.includes('extraResources'), 'vue.config.js missing extraResources');
assert(
  vueConfig.includes("from: 'build/netease-url-backend/Netease_url-main'"),
  'electron-builder must copy prepared backend resources'
);
assert(
  vueConfig.includes("to: 'Netease_url-main'"),
  'prepared backend must land at resources/Netease_url-main'
);

const services = read('src/electron/services.js');
assert(
  services.includes('process.resourcesPath'),
  'Electron backend lookup must include packaged resources'
);
assert(
  services.includes("path.join(process.cwd(), 'build', 'netease-url-backend')"),
  'Electron backend lookup must include prepared dev resources'
);
assert(
  services.includes("app.getPath('userData')"),
  'Electron backend runtime data must default to userData, not packaged resources'
);
assert(
  services.includes('NETEASE_URL_RUNTIME_DIR'),
  'Electron backend runtime directory must be externally configurable'
);
for (const envName of ['DOWNLOADS_DIR', 'LOG_FILE', 'COOKIE_FILE']) {
  assert(
    services.includes(envName),
    `Electron backend launcher must pass writable ${envName}`
  );
}
assert(
  services.includes('fs.mkdirSync(dir, { recursive: true })'),
  'Electron backend launcher must create writable runtime directories before spawn'
);

const backendRoot = path.join(
  root,
  'build',
  'netease-url-backend',
  'Netease_url-main'
);
for (const relativePath of [
  'main.py',
  'music_api.py',
  'music_downloader.py',
  path.join('.venv', 'Scripts', 'python.exe'),
]) {
  assert(
    fs.existsSync(path.join(backendRoot, relativePath)),
    `prepared backend missing ${relativePath}; run yarn netease-url:prepare-backend`
  );
}

console.log('Netease URL delivery readiness check passed.');
