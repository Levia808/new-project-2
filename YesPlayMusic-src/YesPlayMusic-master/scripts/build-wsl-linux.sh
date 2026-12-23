#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C.UTF-8
export npm_config_offline=false
[[ ( $# == 4 || $# == 6 ) && $(uname -m) == x86_64 && $(id -u) != 0 ]] || { echo 'Use a non-root x86_64 Linux build session.' >&2; exit 2; }
exported=$1 electron=$2 python_version=$3 version=$4
build_mode=${5:-wsl}
output_root=${6:-$exported}
[[ ($build_mode == wsl && $# == 4) || ($build_mode == docker && $# == 6) ]] || { echo 'Use either WSL mode (4 args) or Docker mode (6 args).' >&2; exit 2; }
[[ $output_root == /* && -d $output_root && ! -e $output_root/artifacts && ! -L $output_root/artifacts ]] || { echo 'Artifact output must be a fresh existing directory.' >&2; exit 2; }
work=$(mktemp -d /tmp/aria-wsl-build.XXXXXXXX)
printf 'Linux build work directory: %s\n' "$work"
filesystem=$(stat -f -c '%T' "$work")
if [[ $build_mode == wsl ]]; then
  [[ $filesystem == ext2/ext3 ]] || { echo 'Expected WSL native ext4 workspace.' >&2; exit 2; }
else
  [[ $filesystem == ext2/ext3 || $filesystem == overlayfs ]] || { echo "Unsupported container work filesystem: $filesystem" >&2; exit 2; }
fi
cp -R "$exported/source" "$exported/verified-runtime" "$work/"
(cd "$work/source" && sha256sum --strict --quiet -c "$exported/SOURCE-SHA256SUMS.txt")
sed -i 's/\r$//' "$work/verified-runtime/SHA256SUMS"
(cd "$work/verified-runtime" && sha256sum --strict --quiet -c SHA256SUMS)
node_version=24.11.1
if [[ $build_mode == docker ]]; then
  [[ $(node --version) == "v$node_version" ]] || { echo "Expected Node.js $node_version in the pinned builder image." >&2; exit 2; }
  npm --version
  export npm_config_cache="$work/npm-cache" ELECTRON_CACHE="$work/electron-cache" ELECTRON_BUILDER_CACHE="$work/builder-cache"
else
  node_archive=node-v${node_version}-linux-x64.tar.xz
  node_origin=https://nodejs.org/dist/v${node_version}
  cd "$work"
  curl --fail --silent --show-error --location --max-time 180 --output "$node_archive" "$node_origin/$node_archive"
  curl --fail --silent --show-error --location --max-time 30 --output node-shasums.txt "$node_origin/SHASUMS256.txt"
  awk -v file="$node_archive" '$2 == file { print; ++n } END { if (n != 1) exit 1 }' node-shasums.txt | sha256sum --strict -c -
  tar -xf "$node_archive"
  export PATH="$work/node-v${node_version}-linux-x64/bin:$PATH"
  export npm_config_cache="$work/npm-cache" ELECTRON_CACHE="$work/electron-cache" ELECTRON_BUILDER_CACHE="$work/builder-cache"
  node --version
  npm --version
fi
project="$work/source/YesPlayMusic-src/YesPlayMusic-master"
cd "$project"
( set -o noclobber; printf '%s\n' aria-package-build-v1 > .aria-package-build )
command -v dpkg-deb unsquashfs >/dev/null
# The private work directory is writable; package files remain readable after root installation.
umask 022
node -e 'const p=require("./package.json"), l=require("./package-lock.json"); const expected=process.argv[1]; if(p.devDependencies.electron!==expected || l.packages["node_modules/electron"].version!==expected) process.exit(1)' "$electron"
backend="$project/build/netease-url-backend/Netease_url-main"
mkdir -p "$(dirname "$backend")"
cp -a "$work/source/Netease_url-main" "$project/Netease_url-main"
cp -a "$work/source/Netease_url-main" "$backend"
mkdir "$backend/.venv"
tar -xzf "$work/verified-runtime/python.tar.gz" --strip-components=1 -C "$backend/.venv"
python="$backend/.venv/bin/python3"
node scripts/check-package-inputs.cjs preflight "$project"
"$python" -I -c 'import sys,struct; assert sys.version.split()[0]==sys.argv[1] and struct.calcsize("P")==8; print(sys.version)' "$python_version"
"$python" -I -m pip --isolated install --no-index --no-deps --only-binary=:all: --find-links "$work/verified-runtime/wheels" -r "$backend/requirements.txt"
"$python" -I -m pip --isolated check
"$python" -I -c 'import aiohttp,certifi,cryptography,flask,PIL,requests,ssl; ssl.create_default_context(cafile=certifi.where())'
"$python" -E -s -B -X utf8 tests/packaging/staged-backend-smoke.py "$backend" --desktop
npm ci --legacy-peer-deps --no-audit --no-fund
node scripts/patch-netease-api-proxy.cjs
node --test --test-isolation=none tests/netease-api-proxy.test.cjs tests/v90_20261205_phase2_behavior_check.js tests/desktop-ipc.test.js tests/packaged-backend.test.js tests/local-api-trust.test.js tests/packaging/test_phase6_qa_isolation.cjs tests/packaging/test_phase6_cache_migration.cjs
targets=(deb AppImage)
artifacts=("aria_${version}_amd64.deb" "Aria-${version}-linux-x86_64.AppImage")
if [[ ${ARIA_DEB_ONLY:-0} == 1 ]]; then targets=(deb); artifacts=("${artifacts[0]}"); fi
NODE_OPTIONS=--openssl-legacy-provider node node_modules/@vue/cli-service/bin/vue-cli-service.js electron:build --linux "${targets[@]}" --x64 --publish never
for artifact in "${artifacts[@]}"; do
  node scripts/check-package-inputs.cjs verify-artifact "dist_electron/$artifact"
done
mkdir "$output_root/artifacts"
for artifact in "${artifacts[@]}"; do
  test -s "dist_electron/$artifact"
  cp "dist_electron/$artifact" "$output_root/artifacts/$artifact"
done
(cd "$output_root/artifacts" && sha256sum "${artifacts[@]}")