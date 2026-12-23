const childProcess = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const DEB_OUT = path.join(projectRoot, 'dist_electron', 'aria_0.4.10_amd64.deb');
const LINUX_UNPACKED = path.join(projectRoot, 'dist_electron', 'linux-unpacked');
const CLEAN_VENV = path.join(
  projectRoot,
  'build',
  'netease-url-backend',
  'Netease_url-main',
  '.venv'
);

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

function assertPreconditions() {
  if (!fs.existsSync(path.join(LINUX_UNPACKED, 'aria'))) {
    throw new Error(`linux-unpacked build missing. Run electron:build-linux-dir first: ${LINUX_UNPACKED}`);
  }
  if (!fs.existsSync(path.join(CLEAN_VENV, 'bin', 'python3'))) {
    throw new Error(`clean Linux venv missing. Run prepare:linux-runtime first: ${CLEAN_VENV}`);
  }
}

function main() {
  assertPreconditions();

  const wslSrc = '/mnt/c' + projectRoot.replace(/^[A-Za-z]:/, '').replace(/\\/g, '/');
  const wslUnpacked = wslSrc + '/dist_electron/linux-unpacked';
  const wslCleanVenv = wslSrc + '/build/netease-url-backend/Netease_url-main/.venv';
  const wslOut = wslSrc + '/dist_electron/aria_0.4.10_amd64.deb';

  wslExec([
    `set -e`,
    `BUILD="$HOME/.aria-deb-build"`,
    `rm -rf "$BUILD"`,
    `mkdir -p "$BUILD/DEBIAN" "$BUILD/opt/Aria" "$BUILD/usr/share/applications" "$BUILD/usr/share/doc/aria" "$BUILD/usr/share/icons/hicolor"`,
    `echo "[v88] copying app files..."`,
    `cp -a "${wslUnpacked}/." "$BUILD/opt/Aria/"`,
    `echo "[v88] replacing .venv with clean Linux venv..."`,
    `rm -rf "$BUILD/opt/Aria/resources/Netease_url-main/.venv"`,
    `mkdir -p "$BUILD/opt/Aria/resources/Netease_url-main"`,
    `cp -a "${wslCleanVenv}" "$BUILD/opt/Aria/resources/Netease_url-main/.venv"`,
    `cat > "$BUILD/DEBIAN/control" <<'EOF'`,
    `Package: aria`,
    `Version: 0.4.10`,
    `License: unknown`,
    `Vendor: qier222 <qier222@outlook.com>`,
    `Architecture: amd64`,
    `Maintainer: qier222 <qier222@outlook.com>`,
    `Installed-Size: 400000`,
    `Depends: libgtk-3-0, libnotify4, libnss3, libxss1, libxtst6, xdg-utils, libatspi2.0-0, libuuid1, libsecret-1-0, fonts-noto-cjk, libasound2`,
    `Recommends: libappindicator3-1`,
    `Section: default`,
    `Priority: optional`,
    `Homepage: https://github.com/Levia808/Aria#readme`,
    `Description: Aria music player for Netease Music`,
    ` Aria is a music player for Netease Music, built with Electron.`,
    `EOF`,
    `cat > "$BUILD/usr/share/applications/aria.desktop" <<'EOF'`,
    `[Desktop Entry]`,
    `Name=Aria`,
    `Exec=/opt/Aria/aria %U`,
    `Terminal=false`,
    `Type=Application`,
    `Icon=aria`,
    `StartupWMClass=Aria`,
    `Comment=Aria music player for Netease Music`,
    `Categories=Music;`,
    `EOF`,
    `gzip -9 -c > "$BUILD/usr/share/doc/aria/changelog.gz" <<'EOF'`,
    `aria (0.4.10) stable; urgency=medium`,
    ``,
    `  * Linux runtime: self-contained CPython 3.11 venv bundled`,
    `  * Linux runtime: rust-napi linux-x64-gnu binary bundled`,
    ``,
    ` -- Aria <qier222@outlook.com>  Mon, 10 Aug 2026 00:00:00 +0800`,
    `EOF`,
    `for size in 16x16 24x24 32x32 48x48 64x64 128x128 256x256 512x512 1024x1024; do`,
    `  dir="$BUILD/usr/share/icons/hicolor/$size/apps"`,
    `  mkdir -p "$dir"`,
    `  cp "${wslSrc}/build/icons/$size.png" "$dir/aria.png"`,
    `done`,
    `dir="$BUILD/usr/share/icons/hicolor/88x88/apps"`,
    `mkdir -p "$dir"`,
    `cp "${wslSrc}/build/icons/menu@88.png" "$dir/aria.png"`,
    `echo "[v88] building package with dpkg-deb..."`,
    `dpkg-deb --build --root-owner-group "$BUILD" "${wslOut}"`,
    `echo "[v88] done: ${wslOut}"`,
    `ls -la "${wslOut}"`,
  ]);

  if (!fs.existsSync(DEB_OUT)) {
    throw new Error(`deb output missing after build: ${DEB_OUT}`);
  }
  console.log(`[v88] deb built: ${DEB_OUT}`);
}

main();
