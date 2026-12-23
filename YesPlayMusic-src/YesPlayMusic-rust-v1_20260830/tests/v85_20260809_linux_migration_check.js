const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) {
    throw new Error(message);
  }
}

const services = read('src/electron/services.js');
const background = read('src/background.js');
const prepareBackend = read('scripts/v1_20260627_prepare_netease_url_backend.js');
const prepareLinuxNativeModules = read(
  'scripts/v86_20260809_prepare_linux_native_modules.js'
);
const vueConfig = read('vue.config.js');
const packageJson = JSON.parse(read('package.json'));

assert(
  services.includes("path.join('.venv', 'bin', 'python3')") &&
    services.includes("path.join('.venv', 'bin', 'python')"),
  'services.js must resolve Linux virtualenv Python runtimes'
);

assert(
  services.includes('resolveNeteaseUrlPython(backendDir)'),
  'services.js must use the cross-platform Python resolver before spawning'
);

assert(
  prepareBackend.includes("path.join('.venv', 'bin', 'python3')") &&
    prepareBackend.includes("path.join('.venv', 'bin', 'python')"),
  'backend prepare script must accept Linux virtualenv Python runtimes'
);

assert(
  background.includes("appendSwitch('disable-gpu-sandbox')") &&
    background.includes("appendSwitch('no-sandbox')") &&
    background.includes("appendSwitch('in-process-gpu')"),
  'background.js must apply Linux Electron display compatibility switches'
);

assert(
  prepareLinuxNativeModules.includes('rust-napi-linux-x64-gnu') &&
    prepareLinuxNativeModules.includes('rust-napi.linux-x64-gnu.node'),
  'Linux native module prepare script must install rust-napi linux x64 gnu binding'
);

assert(
  vueConfig.includes("icon: 'build/icons'"),
  'electron-builder Linux icon must point to the PNG icon directory'
);

assert(
  packageJson.scripts &&
    packageJson.scripts['prepare:linux-native-modules'] &&
    packageJson.scripts['electron:build-linux-dir'] &&
    packageJson.scripts['electron:build-linux-tar'] &&
    packageJson.scripts['electron:build-linux-deb'] &&
    packageJson.scripts['electron:build-linux-deb:mirror'] &&
    packageJson.scripts['electron:build-linux'],
  'package.json must expose Linux Electron build scripts'
);

console.log('Linux migration checks passed.');
