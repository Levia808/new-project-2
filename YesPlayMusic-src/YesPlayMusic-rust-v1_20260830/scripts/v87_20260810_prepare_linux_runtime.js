const childProcess = require('child_process');
const fs = require('fs');
const https = require('https');
const os = require('os');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const BACKEND_RELATIVE = path.join('build', 'netease-url-backend', 'Netease_url-main');
const VENV_DIR = path.join(projectRoot, BACKEND_RELATIVE, '.venv');
const RUST_NAPI_DIR = path.join(
  projectRoot,
  'node_modules',
  '@unblockneteasemusic',
  'rust-napi'
);
const RUST_NAPI_LINUX_BINARY = path.join(
  RUST_NAPI_DIR,
  'rust-napi.linux-x64-gnu.node'
);

const PYTHON_VERSION = '3.11.15';
const PBS_RELEASE = '20260807';
const PBS_TARBALL = `cpython-${PYTHON_VERSION}+${PBS_RELEASE}-x86_64-unknown-linux-gnu-install_only.tar.gz`;
const PBS_URL = `https://registry.npmmirror.com/-/binary/python-build-standalone/${PBS_RELEASE}/${PBS_TARBALL}`;
const PIP_MIRROR = process.env.PIP_INDEX_URL || 'https://pypi.tuna.tsinghua.edu.cn/simple';

const REQUIREMENTS = path.join(projectRoot, BACKEND_RELATIVE, 'requirements.txt');

function download(url, destination) {
  return new Promise((resolve, reject) => {
    const request = https.get(url, response => {
      if (
        response.statusCode >= 300 &&
        response.statusCode < 400 &&
        response.headers.location
      ) {
        response.resume();
        download(response.headers.location, destination).then(resolve, reject);
        return;
      }
      if (response.statusCode !== 200) {
        response.resume();
        reject(new Error(`Download failed: ${response.statusCode} ${url}`));
        return;
      }
      const file = fs.createWriteStream(destination);
      response.pipe(file);
      file.on('finish', () => file.close(resolve));
      file.on('error', reject);
    });
    request.on('error', reject);
  });
}

function run(command, args, options = {}) {
  return childProcess.spawnSync(command, args, {
    stdio: 'inherit',
    windowsHide: true,
    ...options,
  });
}

function isElfFile(filePath) {
  if (!fs.existsSync(filePath)) return false;
  try {
    const fd = fs.openSync(filePath, 'r');
    const buffer = Buffer.alloc(4);
    fs.readSync(fd, buffer, 0, 4, 0);
    fs.closeSync(fd);
    return buffer[0] === 0x7f && buffer[1] === 0x45 && buffer[2] === 0x4c && buffer[3] === 0x46;
  } catch {
    return false;
  }
}

function wslExec(scriptLines) {
  const script = scriptLines.join('\n');
  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-wsl-'));
  const scriptFile = path.join(tmpRoot, 'run.sh');
  fs.writeFileSync(scriptFile, script, 'utf8');
  const wslScript = '/mnt/c' + scriptFile.replace(/^[A-Za-z]:/, '').replace(/\\/g, '/');
  const result = childProcess.spawnSync('wsl.exe', ['bash', wslScript], {
    stdio: 'inherit',
    windowsHide: true,
    encoding: 'utf8',
  });
  fs.rmSync(tmpRoot, { recursive: true, force: true });
  if (result.status !== 0) {
    throw new Error(`WSL command failed with exit code ${result.status}`);
  }
}

function ensureWslAvailable() {
  const probe = childProcess.spawnSync('wsl.exe', ['bash', '-c', 'echo wsl-ok'], {
    stdio: 'pipe',
    windowsHide: true,
    encoding: 'utf8',
  });
  if (probe.status !== 0 || !/wsl-ok/.test(probe.stdout || '')) {
    throw new Error(
      'WSL is not available. This script requires WSL2 with an installed Linux distro (e.g. Ubuntu) to build the Linux Python runtime.'
    );
  }
}

function prepareRustNapi() {
  if (fs.existsSync(RUST_NAPI_LINUX_BINARY)) {
    console.log(`[v87] Linux rust-napi binary already exists: ${RUST_NAPI_LINUX_BINARY}`);
    return;
  }
  console.log('[v87] preparing Linux rust-napi binary via v86 script');
  const v86 = path.join(__dirname, 'v86_20260809_prepare_linux_native_modules.js');
  const result = run(process.execPath, [v86]);
  if (result.status !== 0) {
    throw new Error('v86 script failed to prepare the Linux rust-napi binary');
  }
  if (!fs.existsSync(RUST_NAPI_LINUX_BINARY)) {
    throw new Error(`rust-napi Linux binary still missing: ${RUST_NAPI_LINUX_BINARY}`);
  }
}

function prepareBackendStaging() {
  const mainPy = path.join(projectRoot, BACKEND_RELATIVE, 'main.py');
  if (fs.existsSync(mainPy)) return;
  console.log('[v87] backend staging missing, running prepare:netease-url-backend');
  const v1 = path.join(__dirname, 'v1_20260627_prepare_netease_url_backend.js');
  const result = run(process.execPath, [v1]);
  if (result.status !== 0) {
    throw new Error('prepare:netease-url-backend failed');
  }
}

async function buildLinuxVenv() {
  const python3 = path.join(VENV_DIR, 'bin', 'python3');
  if (isElfFile(python3)) {
    console.log(`[v87] Linux venv already exists: ${python3}`);
    return;
  }
  ensureWslAvailable();
  prepareBackendStaging();

  if (!fs.existsSync(REQUIREMENTS)) {
    throw new Error(`requirements.txt not found: ${REQUIREMENTS}`);
  }

  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-linux-runtime-'));
  const tarball = path.join(tmpRoot, PBS_TARBALL);
  const venvTar = path.join(tmpRoot, 'linux-venv.tar.gz');
  const requirementsWin = REQUIREMENTS;

  console.log(`[v87] downloading standalone CPython ${PYTHON_VERSION}: ${PBS_URL}`);
  await download(PBS_URL, tarball);

  console.log('[v87] building venv inside WSL (extract + pip install)…');
  const wslTmp = '/mnt/c' + tmpRoot.replace(/^[A-Za-z]:/, '').replace(/\\/g, '/');
  const wslRequirements = '/mnt/c' + REQUIREMENTS.replace(/^[A-Za-z]:/, '').replace(/\\/g, '/');
  const wslVenvTar = path.join(wslTmp, 'linux-venv.tar.gz').replace(/\\/g, '/');

  wslExec([
    `set -e`,
    `BUILD="$HOME/.aria-linux-runtime-build"`,
    `rm -rf "$BUILD"`,
    `mkdir -p "$BUILD"`,
    `tar -xzf "${wslTmp}/${PBS_TARBALL}" -C "$BUILD"`,
    `"$BUILD/python/bin/python3.11" -m pip install --no-cache-dir -q -i ${PIP_MIRROR} -r "${wslRequirements}"`,
    `mkdir -p "$BUILD/venv"`,
    `cp -rL "$BUILD/python/bin" "$BUILD/venv/bin"`,
    `cp -rL "$BUILD/python/lib" "$BUILD/venv/lib"`,
    `cp -rL "$BUILD/python/include" "$BUILD/venv/include"`,
    `if [ -d "$BUILD/python/ssl" ]; then cp -rL "$BUILD/python/ssl" "$BUILD/venv/ssl"; fi`,
    `rm -f "$BUILD/venv/bin/python3" "$BUILD/venv/bin/python"`,
    `cp "$BUILD/venv/bin/python3.11" "$BUILD/venv/bin/python3"`,
    `cp "$BUILD/venv/bin/python3.11" "$BUILD/venv/bin/python"`,
    `tar -czf "${wslVenvTar}" -C "$BUILD/venv" .`,
    `echo "[v87] WSL venv build done"`,
  ]);

  console.log('[v87] installing Linux venv into build staging…');
  fs.rmSync(VENV_DIR, { recursive: true, force: true });
  fs.mkdirSync(VENV_DIR, { recursive: true });
  const extract = run('tar', ['-xzf', venvTar, '-C', VENV_DIR]);
  if (extract.status !== 0) {
    throw new Error('failed to extract Linux venv into staging');
  }

  const finalPython3 = path.join(VENV_DIR, 'bin', 'python3');
  if (!isElfFile(finalPython3)) {
    throw new Error(`Linux venv installation incomplete: ${finalPython3} is not an ELF executable`);
  }
  console.log(`[v87] Linux venv ready at ${VENV_DIR}`);
}

async function main() {
  prepareRustNapi();
  await buildLinuxVenv();
  console.log('[v87] Linux runtime preparation complete.');
}

main().catch(error => {
  console.error(error.message || error);
  process.exit(1);
});
