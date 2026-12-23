const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const backendRoot = path.join(
  root,
  'build',
  'netease-url-backend',
  'Netease_url-main'
);

const required = [
  'main.py',
  'music_api.py',
  'music_downloader.py',
  'qr_login.py',
  'requirements.txt',
  path.join('.venv', 'Scripts', 'python.exe'),
  path.join('runtime', 'config'),
];

for (const relativePath of required) {
  const fullPath = path.join(backendRoot, relativePath);
  if (!fs.existsSync(fullPath)) {
    throw new Error(`Prepared backend resource missing: ${relativePath}`);
  }
}

const packagedMain = fs.readFileSync(path.join(backendRoot, 'main.py'), 'utf8');
if (!packagedMain.includes("'ffmpeg': ffmpeg_info")) {
  throw new Error('Prepared backend main.py does not expose ffmpeg diagnostics');
}

function walk(dir, matches = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walk(fullPath, matches);
    } else if (/\.(log|pid|pyc|pyo)$/i.test(entry.name)) {
      matches.push(fullPath);
    }
  }
  return matches;
}

const dirtyRuntimeFiles = walk(backendRoot);
if (dirtyRuntimeFiles.length > 0) {
  throw new Error(
    `Prepared backend contains runtime/cache files:\n${dirtyRuntimeFiles
      .slice(0, 20)
      .join('\n')}`
  );
}

console.log('Netease URL backend packaging check passed.');
