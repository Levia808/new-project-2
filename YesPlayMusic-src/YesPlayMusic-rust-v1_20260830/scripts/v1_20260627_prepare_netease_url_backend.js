const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const backendDirName = 'Netease_url-main';
const defaultSource = path.resolve(projectRoot, '..', '..', backendDirName);
const sourceRoot = path.resolve(
  process.env.NETEASE_URL_BACKEND_DIR || defaultSource
);
const outputRoot = path.join(projectRoot, 'build', 'netease-url-backend');
const outputBackend = path.join(outputRoot, backendDirName);

const requiredFiles = [
  'main.py',
  'music_api.py',
  'music_downloader.py',
  'qr_login.py',
  'requirements.txt',
];

const requiredDirs = ['assets', 'runtime/config', 'tools'];
const pythonRuntimeRelativePaths = [
  path.join('.venv', 'Scripts', 'python.exe'),
  path.join('.venv', 'bin', 'python3'),
  path.join('.venv', 'bin', 'python'),
];

const excludedNames = new Set([
  '__pycache__',
  '.git',
  'node_modules',
  'downloads',
  'dist',
  'logs',
]);

function assertSourceReady() {
  if (!fs.existsSync(sourceRoot)) {
    throw new Error(`Netease URL backend source not found: ${sourceRoot}`);
  }
  for (const file of requiredFiles) {
    const fullPath = path.join(sourceRoot, file);
    if (!fs.existsSync(fullPath)) {
      throw new Error(`Required backend file missing: ${fullPath}`);
    }
  }
  const python = resolvePythonRuntime(sourceRoot);
  if (!python) {
    throw new Error(
      `Backend Python runtime missing. Expected one of: ${pythonRuntimeRelativePaths
        .map(relativePath => path.join(sourceRoot, relativePath))
        .join(', ')}`
    );
  }
}

function resolvePythonRuntime(root) {
  return pythonRuntimeRelativePaths
    .map(relativePath => path.join(root, relativePath))
    .find(candidate => fs.existsSync(candidate));
}

function shouldSkip(name, fullPath) {
  if (excludedNames.has(name)) return true;
  const lowerName = name.toLowerCase();
  if (
    lowerName.endsWith('.log') ||
    lowerName.endsWith('.pid') ||
    lowerName.endsWith('.pyc') ||
    lowerName.endsWith('.pyo')
  ) {
    return true;
  }
  const stat = fs.statSync(fullPath);
  return stat.isFile() && stat.size > 25 * 1024 * 1024;
}

function copyRecursive(src, dest) {
  const stat = fs.statSync(src);
  if (stat.isDirectory()) {
    fs.mkdirSync(dest, { recursive: true });
    for (const entry of fs.readdirSync(src)) {
      const nextSrc = path.join(src, entry);
      if (shouldSkip(entry, nextSrc)) continue;
      copyRecursive(nextSrc, path.join(dest, entry));
    }
    return;
  }
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.copyFileSync(src, dest);
}

function copyRequiredFiles() {
  fs.rmSync(outputBackend, { recursive: true, force: true });
  fs.mkdirSync(outputBackend, { recursive: true });

  for (const file of requiredFiles) {
    copyRecursive(path.join(sourceRoot, file), path.join(outputBackend, file));
  }
  for (const dir of requiredDirs) {
    const sourceDir = path.join(sourceRoot, dir);
    if (fs.existsSync(sourceDir)) {
      copyRecursive(sourceDir, path.join(outputBackend, dir));
    }
  }
  copyRecursive(
    path.join(sourceRoot, '.venv'),
    path.join(outputBackend, '.venv')
  );
}

assertSourceReady();
copyRequiredFiles();
console.log(`Prepared Netease URL backend resources at ${outputBackend}`);
