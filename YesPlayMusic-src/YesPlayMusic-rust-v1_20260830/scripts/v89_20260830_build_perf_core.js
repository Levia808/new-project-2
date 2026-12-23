const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const repoRoot = path.resolve(__dirname, '..');
const cargo =
  fs.existsSync('C:\\Users\\27418\\.cargo\\bin\\cargo.exe')
    ? 'C:\\Users\\27418\\.cargo\\bin\\cargo.exe'
    : 'cargo';
const crateRoot = path.join(repoRoot, 'rust', 'perf-core');
const releaseDir = path.join(repoRoot, 'rust', 'target', 'release');
const dllPath = path.join(releaseDir, 'perf_core.dll');
const nodePath = path.join(releaseDir, 'perf_core.node');

execFileSync(cargo, ['build', '--release'], {
  cwd: crateRoot,
  stdio: 'inherit',
});

fs.copyFileSync(dllPath, nodePath);
console.log(`perf-core copied to ${nodePath}`);
