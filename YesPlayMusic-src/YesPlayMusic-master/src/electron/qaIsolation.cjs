'use strict';

const fs = require('fs');
const path = require('path');

const PATHS = Object.freeze({
  HOME: 'home',
  XDG_CONFIG_HOME: 'config',
  XDG_DATA_HOME: 'data',
  XDG_CACHE_HOME: 'cache',
  XDG_STATE_HOME: 'state',
  XDG_RUNTIME_DIR: 'runtime',
  TMPDIR: 'temp',
});

const PRIVATE_DIRS = Object.freeze({
  userData: 'electron-user-data',
  sessionData: 'electron-session-data',
  appLogs: 'logs',
  providerRuntime: 'provider-runtime-data',
});

function isPathWithin(root, candidate) {
  const relative = path.relative(root, candidate);
  return relative === '' || (!path.isAbsolute(relative) && relative !== '..' && !relative.startsWith(`..${path.sep}`));
}

function deriveQaLayout(env) {
  const runId = env.ARIA_QA_RUN_ID;
  const rootValue = env.ARIA_QA_ROOT;
  if (typeof runId !== 'string' || !/^[a-zA-Z0-9][a-zA-Z0-9_-]{7,63}$/.test(runId)) {
    throw new Error('ARIA_QA_RUN_ID must be a unique 8-64 character identifier');
  }
  if (typeof rootValue !== 'string' || !path.isAbsolute(rootValue)) {
    throw new Error('ARIA_QA_ROOT must be an absolute path');
  }

  const root = path.resolve(rootValue);
  if (root !== rootValue || path.basename(root) !== runId) {
    throw new Error('ARIA_QA_ROOT must be normalized and end in ARIA_QA_RUN_ID');
  }

  const directories = { root };
  for (const [name, child] of Object.entries(PATHS)) {
    const expected = path.join(root, child);
    const supplied = env[name];
    if (typeof supplied !== 'string' || !path.isAbsolute(supplied) || supplied !== expected || path.resolve(supplied) !== expected) {
      throw new Error(`${name} must resolve exactly to the isolated QA ${child} directory`);
    }
    directories[name] = expected;
  }
  for (const [name, child] of Object.entries(PRIVATE_DIRS)) {
    directories[name] = path.join(root, child);
  }
  return { runId, root, directories };
}

function assertNoSymlinkComponents(target) {
  const absolute = path.resolve(target);
  const parsed = path.parse(absolute);
  let current = parsed.root;
  for (const segment of absolute.slice(parsed.root.length).split(path.sep).filter(Boolean)) {
    current = path.join(current, segment);
    const stat = fs.lstatSync(current);
    if (stat.isSymbolicLink()) throw new Error(`QA path contains a symbolic link: ${current}`);
    if (!stat.isDirectory()) throw new Error(`QA path component is not a directory: ${current}`);
  }
}

function assertPrivateOwner(stat, currentUid, label) {
  if (stat.uid !== currentUid) throw new Error(`${label} is not owned by the QA process user`);
  if ((stat.mode & 0o077) !== 0) throw new Error(`${label} must not be accessible to group or other users`);
}

const QA_BACKEND_ENV_KEYS = new Set([
  'PATH', 'HOME', 'TMPDIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
  'XDG_STATE_HOME', 'XDG_RUNTIME_DIR', 'DISPLAY', 'WAYLAND_DISPLAY',
  'DBUS_SESSION_BUS_ADDRESS', 'PULSE_SERVER', 'PIPEWIRE_REMOTE', 'XAUTHORITY',
  'GDK_BACKEND', 'LANG', 'LC_ALL', 'LC_CTYPE', 'LD_LIBRARY_PATH', 'FONTCONFIG_FILE',
  'ARIA_QA_MODE', 'ARIA_QA_ROOT', 'ARIA_QA_RUN_ID', 'NETEASE_URL_PORT',
  'NETEASE_URL_RUNTIME_DIR',
]);

function backendEnvironment(env) {
  if (env.ARIA_QA_MODE !== '1') return { ...env };
  const filtered = Object.fromEntries(Object.entries(env).filter(([key]) => QA_BACKEND_ENV_KEYS.has(key)));
  if (env.ARIA_QA_ALLOW_HTTPS_EGRESS === '1') {
    // The test namespace can reach only this allowlisted proxy; never inherit host proxies.
    filtered.HTTPS_PROXY = 'http://172.31.247.1:3128';
    filtered.NO_PROXY = '127.0.0.1,localhost';
  }
  return filtered;
}
function configureQaIsolation(app, env = process.env, platform = process.platform) {
  if (env.ARIA_QA_MODE === undefined) return { enabled: false };
  if (env.ARIA_QA_MODE !== '1') throw new Error('ARIA_QA_MODE must be exactly 1 when present');
  if (platform !== 'linux') throw new Error('ARIA_QA_MODE is only supported in the isolated Linux QA runtime');
  if (typeof app.isReady === 'function' && app.isReady()) {
    throw new Error('QA paths must be configured before Electron app becomes ready');
  }

  const { runId, root, directories } = deriveQaLayout(env);
  assertNoSymlinkComponents(root);
  const uid = typeof process.getuid === 'function' ? process.getuid() : null;
  if (uid === null) throw new Error('Cannot verify the QA process owner');
  assertPrivateOwner(fs.statSync(root), uid, 'ARIA_QA_ROOT');

  const marker = path.join(root, '.aria-qa-run');
  const markerStat = fs.lstatSync(marker);
  if (!markerStat.isFile() || markerStat.isSymbolicLink()) throw new Error('QA run marker must be a regular file');
  assertPrivateOwner(markerStat, uid, 'QA run marker');
  const markerValue = JSON.parse(fs.readFileSync(marker, 'utf8'));
  if (markerValue.schema !== 1 || markerValue.runId !== runId) throw new Error('QA run marker identity mismatch');

  for (const directory of [...Object.keys(PATHS).map(name => directories[name]), ...Object.keys(PRIVATE_DIRS).map(name => directories[name])]) {
    if (!isPathWithin(root, directory)) throw new Error('Derived QA path escaped ARIA_QA_ROOT');
    fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
    assertNoSymlinkComponents(directory);
    const real = fs.realpathSync(directory);
    if (real !== directory) throw new Error('Resolved QA directory differs from its normalized path');
    assertPrivateOwner(fs.statSync(directory), uid, directory);
  }

  const configuredPort = env.NETEASE_URL_PORT === undefined ? 51230 : Number(env.NETEASE_URL_PORT);
  if (!Number.isInteger(configuredPort) || configuredPort < 1024 || configuredPort > 65535) {
    throw new Error('NETEASE_URL_PORT must be a valid high port inside the isolated network namespace');
  }
  if (typeof app.setPath !== 'function') throw new Error('Electron app.setPath is unavailable');
  app.setPath('userData', directories.userData);
  app.setPath('sessionData', directories.sessionData);
  if (app.getPath('userData') !== directories.userData || app.getPath('sessionData') !== directories.sessionData) {
    throw new Error('Electron did not retain the isolated userData/sessionData paths');
  }
  if (typeof app.setAppLogsPath === 'function') app.setAppLogsPath(directories.appLogs);

  // The Python API must never fall back to an inherited HOME, cwd, or profile path.
  env.NETEASE_URL_RUNTIME_DIR = directories.providerRuntime;
  env.NETEASE_URL_PORT = String(configuredPort);
  delete env.NETEASE_URL_BACKEND_DIR;

  return {
    enabled: true,
    runId,
    root,
    userData: directories.userData,
    sessionData: directories.sessionData,
    providerRuntime: directories.providerRuntime,
    pythonPort: configuredPort,
  };
}

module.exports = { assertNoSymlinkComponents, backendEnvironment, configureQaIsolation, deriveQaLayout, isPathWithin };
