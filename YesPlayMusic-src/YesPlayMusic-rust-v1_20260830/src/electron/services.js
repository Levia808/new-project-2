import clc from '@/electron/safeCliColor';
import checkAuthToken from '../utils/checkAuthToken';
import server from '@neteaseapireborn/api/server';
import { app } from 'electron';
import fs from 'fs';
import http from 'http';
import path from 'path';
import { spawn } from 'child_process';

const NETEASE_URL_PORT = Number(process.env.NETEASE_URL_PORT || 51230);
const BACKEND_DIR_NAME = 'Netease_url-main';
const NETEASE_URL_PYTHON_RELATIVE_PATHS = [
  path.join('.venv', 'Scripts', 'python.exe'),
  path.join('.venv', 'bin', 'python3'),
  path.join('.venv', 'bin', 'python'),
];

function probeNeteaseUrlBackend() {
  return new Promise(resolve => {
    const req = http.get(
      `http://127.0.0.1:${NETEASE_URL_PORT}/health`,
      { timeout: 1500 },
      res => {
        res.resume();
        resolve(res.statusCode >= 200 && res.statusCode < 500);
      }
    );
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
    req.on('error', () => resolve(false));
  });
}

async function waitForNeteaseUrlBackend(timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await probeNeteaseUrlBackend()) return true;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  return probeNeteaseUrlBackend();
}

function resolveNeteaseUrlBackendDir() {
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

  return candidates.find(candidate => {
    if (!candidate) return false;
    return (
      fs.existsSync(path.join(candidate, 'main.py')) &&
      Boolean(resolveNeteaseUrlPython(candidate))
    );
  });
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

export async function startNeteaseMusicApi() {
  // Let user know that the service is starting
  console.log(`${clc.redBright('[NetEase API]')} initiating NCM API`);

  // Load the NCM API.
  await server.serveNcmApi({
    port: 10754,
    moduleDefs: require('../ncmModDef'),
  });
}

export async function startNeteaseUrlBackend() {
  if (await probeNeteaseUrlBackend()) {
    console.log(`${clc.redBright('[Netease URL]')} backend already running`);
    return null;
  }

  const backendDir = resolveNeteaseUrlBackendDir();
  if (!backendDir) {
    console.warn(
      `${clc.redBright('[Netease URL]')} backend not found. Set NETEASE_URL_BACKEND_DIR to the Netease_url-main path.`
    );
    return null;
  }

  const python = resolveNeteaseUrlPython(backendDir);
  if (!python) {
    console.warn(
      `${clc.redBright('[Netease URL]')} backend Python runtime not found in ${backendDir}.`
    );
    return null;
  }

  let runtime;
  try {
    runtime = ensureNeteaseUrlRuntimeEnv();
  } catch (error) {
    console.warn(
      `${clc.redBright('[Netease URL]')} failed to prepare writable runtime directory: ${error.message}`
    );
    return null;
  }

  const child = spawn(python, ['main.py'], {
    cwd: backendDir,
    windowsHide: true,
    env: {
      ...process.env,
      HOST: '127.0.0.1',
      PORT: String(NETEASE_URL_PORT),
      PYTHONIOENCODING: 'utf-8',
      RUNTIME_DIR: runtime.runtimeRoot,
      ...runtime.env,
    },
    stdio: ['ignore', 'ignore', 'pipe'],
  });

  if (child.stderr) {
    child.stderr.on('data', data => {
      const message = String(data || '').trim();
      if (message) {
        console.warn(`${clc.redBright('[Netease URL]')} ${message}`);
      }
    });
  }
  child.on('error', error => {
    console.warn(`${clc.redBright('[Netease URL]')} failed to start: ${error.message}`);
  });
  child.on('exit', (code, signal) => {
    console.log(
      `${clc.redBright('[Netease URL]')} backend exited with code ${code}, signal ${signal}`
    );
  });

  console.log(
    `${clc.redBright('[Netease URL]')} starting backend on ${NETEASE_URL_PORT}, runtime ${runtime.runtimeRoot}`
  );
  const ready = await waitForNeteaseUrlBackend();
  if (!ready) {
    console.warn(
      `${clc.redBright('[Netease URL]')} backend did not become ready on ${NETEASE_URL_PORT} within 15 seconds`
    );
  } else {
    console.log(
      `${clc.redBright('[Netease URL]')} backend ready on ${NETEASE_URL_PORT}`
    );
  }
  return child;
}
