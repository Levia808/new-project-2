import clc from '@/electron/safeCliColor';
import checkAuthToken from '../utils/checkAuthToken';
import server from '@neteaseapireborn/api/server';
import { app } from 'electron';
import fs from 'fs';
import http from 'http';
import path from 'path';
import { spawn } from 'child_process';
const { AUTH_HEADER, requestStatus } = require('./localApiTrust');
const { backendEnvironment } = require('./qaIsolation.cjs');

export let NETEASE_URL_PORT = Number(process.env.NETEASE_URL_PORT || 51230);

export function configureNeteaseUrlPort(port) {
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error('Invalid Netease URL service port');
  }
  NETEASE_URL_PORT = port;
}
const BACKEND_DIR_NAME = 'Netease_url-main';
const NETEASE_URL_PYTHON_RELATIVE_PATHS = [
  path.join('.venv', 'python.exe'),
  path.join('.venv', 'Scripts', 'python.exe'),
  path.join('.venv', 'bin', 'python3'),
  path.join('.venv', 'bin', 'python'),
];

function probeNeteaseUrlBackend(token) {
  return new Promise(resolve => {
    let timer;
    const done = ready => {
      clearTimeout(timer);
      resolve(ready);
    };
    const req = http.get(
      `http://127.0.0.1:${NETEASE_URL_PORT}/health?probe=ready`,
      { headers: { [AUTH_HEADER]: token } },
      res => {
        if (res.statusCode !== 200) {
          done(false);
          req.destroy();
          return;
        }
        let body = '';
        res.setEncoding('utf8');
        res.on('data', chunk => {
          body += chunk;
          if (body.length > 4096) {
            done(false);
            req.destroy();
          }
        });
        res.on('error', () => done(false));
        res.on('end', () => {
          try {
            const payload = JSON.parse(body);
            done(payload.success === true && payload.data?.service === 'running');
          } catch {
            done(false);
          }
        });
      }
    );
    timer = setTimeout(() => {
      done(false);
      req.destroy();
    }, 1500);
    req.on('error', () => done(false));
  });
}

async function waitForNeteaseUrlBackend(token, isActive, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (isActive() && Date.now() < deadline) {
    if (await probeNeteaseUrlBackend(token)) return isActive();
    if (isActive()) await new Promise(resolve => setTimeout(resolve, 250));
  }
  return false;
}

function hasBackendRuntime(dir) {
  return (
    fs.existsSync(path.join(dir, 'main.py')) &&
    Boolean(resolveNeteaseUrlPython(dir))
  );
}

function resolveNeteaseUrlBackendDir() {
  if (app.isPackaged) {
    // Installed builds must not launch a backend found in the caller's working directory.
    const bundled = path.join(process.resourcesPath, BACKEND_DIR_NAME);
    return hasBackendRuntime(bundled) ? bundled : undefined;
  }
  const roots = [
    process.env.NETEASE_URL_BACKEND_DIR,
    process.resourcesPath,
    path.join(process.cwd(), 'build', 'netease-url-backend'),
    process.cwd(),
    __dirname,
  ].filter(Boolean);
  const candidates = [];

  for (const root of roots) {
    candidates.push(root);
    let current = path.resolve(root);
    for (let i = 0; i < 5; i++) {
      candidates.push(path.join(current, BACKEND_DIR_NAME));
      candidates.push(path.join(current, '..', BACKEND_DIR_NAME));
      const parent = path.dirname(current);
      if (parent === current) break;
      current = parent;
    }
  }

  return candidates.find(hasBackendRuntime);
}

function resolveNeteaseUrlPython(backendDir) {
  return NETEASE_URL_PYTHON_RELATIVE_PATHS.map(relativePath =>
    path.join(backendDir, relativePath)
  ).find(candidate => fs.existsSync(candidate));
}

function resolveNeteaseUrlRuntimeRoot() {
  if (process.env.NETEASE_URL_RUNTIME_DIR) {
    return path.resolve(process.env.NETEASE_URL_RUNTIME_DIR);
  }

  try {
    return path.join(app.getPath('userData'), 'netease-url');
  } catch (error) {
    const fallbackRoot =
      process.env.APPDATA ||
      process.env.LOCALAPPDATA ||
      process.env.USERPROFILE ||
      process.cwd();
    return path.join(fallbackRoot, 'Aria', 'netease-url');
  }
}

function ensureNeteaseUrlRuntimeEnv() {
  const runtimeRoot = resolveNeteaseUrlRuntimeRoot();
  const downloadsDir = path.join(runtimeRoot, 'downloads');
  const logFile = path.join(runtimeRoot, 'logs', 'music_api.log');
  const cookieFile = path.join(runtimeRoot, 'config', 'cookie.txt');

  for (const dir of [
    downloadsDir,
    path.dirname(logFile),
    path.dirname(cookieFile),
  ]) {
    fs.mkdirSync(dir, { recursive: true });
  }

  return {
    runtimeRoot,
    env: {
      DOWNLOADS_DIR: downloadsDir,
      LOG_FILE: logFile,
      COOKIE_FILE: cookieFile,
    },
  };
}

export async function startNeteaseMusicApi(token) {
  // Let user know that the service is starting
  console.log(`${clc.redBright('[NetEase API]')} initiating NCM API`);

  // Load the NCM API.
  const provider = await server.serveNcmApi({
    host: '127.0.0.1',
    port: '0',
    moduleDefs: require('../ncmModDef'),
  });
  const listener = provider.server;
  // Replace the package's only request listener before awaiting any other I/O.
  // Pin the package contract rather than leaving an unguarded fallback.
  const handlers = listener.listeners('request');
  if (handlers.length !== 1 || handlers[0] !== provider) {
    listener.close();
    throw new Error('Unexpected NetEase API listener contract');
  }
  listener.removeListener('request', provider);
  listener.on('request', (req, res) => {
    const status = requestStatus(req, token, { host: `127.0.0.1:${listener.address()?.port}` });
    if (status) { res.writeHead(status).end(); return; }
    delete req.headers[AUTH_HEADER];
    provider(req, res);
  });
  if (!listener.listening) {
    await new Promise((resolve, reject) => {
      const onListening = () => {
        listener.removeListener('error', onError);
        resolve();
      };
      const onError = error => {
        listener.removeListener('listening', onListening);
        reject(error);
      };
      listener.once('listening', onListening);
      listener.once('error', onError);
    });
  }
  return listener;
}

export async function startNeteaseUrlBackend({ onChild, isStopping, token }) {
  if (isStopping()) return false;

  const backendDir = resolveNeteaseUrlBackendDir();
  if (!backendDir) {
    console.warn(
      `${clc.redBright('[Netease URL]')} ${app.isPackaged ? 'bundled backend runtime not found' : 'backend not found; set NETEASE_URL_BACKEND_DIR'}`
    );
    return false;
  }

  const python = resolveNeteaseUrlPython(backendDir);
  if (!python) {
    console.warn(
      `${clc.redBright('[Netease URL]')} backend Python runtime not found in ${backendDir}.`
    );
    return false;
  }

  let runtime;
  try {
    runtime = ensureNeteaseUrlRuntimeEnv();
  } catch (error) {
    console.warn(
      `${clc.redBright('[Netease URL]')} failed to prepare writable runtime directory: ${error.message}`
    );
    return false;
  }

  const pythonArgs = app.isPackaged ? ['-E', '-s', '-B', '-X', 'utf8', 'main.py'] : ['main.py'];
  const child = spawn(python, pythonArgs, {
    cwd: backendDir,
    windowsHide: true,
    env: {
      ...backendEnvironment(process.env),
      HOST: '127.0.0.1',
      PORT: String(NETEASE_URL_PORT),
      ARIA_LOCAL_SESSION: token,
      PYTHONIOENCODING: 'utf-8',
      RUNTIME_DIR: runtime.runtimeRoot,
      ...runtime.env,
    },
    stdio: ['ignore', 'ignore', 'pipe'],
  });

  onChild(child);
  let active = true;
  if (child.stderr) {
    child.stderr.on('data', data => {
      const message = String(data || '').trim();
      if (message) {
        console.warn(`${clc.redBright('[Netease URL]')} ${message}`);
      }
    });
  }
  child.on('error', error => {
    active = false;
    console.warn(`${clc.redBright('[Netease URL]')} failed to start: ${error.message}`);
  });
  child.on('exit', (code, signal) => {
    active = false;
    console.log(
      `${clc.redBright('[Netease URL]')} backend exited with code ${code}, signal ${signal}`
    );
  });

  console.log(
    `${clc.redBright('[Netease URL]')} starting backend on ${NETEASE_URL_PORT}, runtime ${runtime.runtimeRoot}`
  );
  const ready = await waitForNeteaseUrlBackend(token, () => active && !isStopping());
  if (isStopping()) return false;
  if (!ready) {
    console.warn(
      `${clc.redBright('[Netease URL]')} backend did not become ready on ${NETEASE_URL_PORT} within 15 seconds`
    );
  } else {
    console.log(
      `${clc.redBright('[Netease URL]')} backend ready on ${NETEASE_URL_PORT}`
    );
  }
  return ready;
}
