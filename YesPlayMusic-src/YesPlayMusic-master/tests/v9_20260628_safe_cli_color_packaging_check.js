const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

for (const file of [
  'src/background.js',
  'src/electron/globalShortcut.js',
  'src/electron/ipcMain.js',
  'src/electron/services.js',
]) {
  const source = read(file);
  assert(
    source.includes("@/electron/safeCliColor"),
    `${file} must use the packaged-safe cli color adapter`
  );
  assert(
    !source.includes("require('cli-color')") &&
      !source.includes("from 'cli-color'"),
    `${file} must not directly require cli-color in the Electron main process`
  );
}

const adapter = read('src/electron/safeCliColor.js');
assert(
  adapter.includes("require('cli-color')") &&
    adapter.includes('blueBright: passthrough') &&
    adapter.includes('redBright: passthrough'),
  'safeCliColor adapter must fall back when cli-color is absent from packaged resources'
);

console.log('Safe cli-color packaging check passed.');
