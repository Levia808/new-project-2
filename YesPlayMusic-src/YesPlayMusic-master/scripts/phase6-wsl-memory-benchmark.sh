#!/usr/bin/env bash
set -euo pipefail

# Disabled after the Phase 6A isolation incident. This legacy WSLg runner can
# reach host profiles, local services, D-Bus and audio sessions; do not re-enable
# until replaced by the independently inspected QA namespace runner.
echo 'BLOCKED: legacy WSLg GUI benchmark is disabled pending independent QA isolation.' >&2
exit 78
umask 077

usage() {
  echo "Usage: $0 <appimage> <sha256> <new-output-directory> <scenario> [duration-seconds=180] [warmup-seconds=30]" >&2
  exit 2
}
[[ $# -ge 4 && $# -le 6 ]] || usage
source_artifact=$(realpath "$1")
sha256=${2,,}
output=$3
scenario=$4
duration=${5:-180}
warmup=${6:-30}
[[ -f $source_artifact && $sha256 =~ ^[0-9a-f]{64}$ ]] || usage
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]] || { echo 'Use non-root x86_64 Linux.' >&2; exit 2; }
[[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]] || { echo 'A GUI session is required; headless runs are not accepted.' >&2; exit 2; }
actual=$(sha256sum "$source_artifact" | awk '{print $1}')
[[ $actual == "$sha256" ]] || { echo "AppImage SHA-256 mismatch: $actual" >&2; exit 1; }
[[ ! -e $output ]] || { echo "Refusing to overwrite existing evidence directory: $output" >&2; exit 1; }

script_dir=$(dirname "$(realpath "$0")")
sampler="$script_dir/../tests/packaging/linux-memory-sampler.py"
cdp_sampler="$script_dir/../tests/packaging/linux-cdp-memory-sampler.cjs"
[[ -f $sampler && -f $cdp_sampler ]] || { echo 'Missing Linux sampler source.' >&2; exit 1; }
mkdir -p "$(dirname "$output")"
work=$(mktemp -d /tmp/aria-phase6-memory-run.XXXXXXXX)
trap 'case "$work" in /tmp/aria-phase6-memory-run.*) rm -rf -- "$work" ;; *) echo "Refusing unexpected temp cleanup path: $work" >&2 ;; esac' EXIT

# Keep the Phase 5 baseline untouched; only the byte-identical temporary copy is made executable.
artifact="$work/Aria.AppImage"
cp -- "$source_artifact" "$artifact"
chmod u+x "$artifact"
actual=$(sha256sum "$artifact" | awk '{print $1}')
[[ $actual == "$sha256" ]] || { echo "Copied AppImage SHA-256 mismatch: $actual" >&2; exit 1; }

# Prepare AppImage dependencies in an isolated directory using signed Ubuntu packages; do not install or alter apt state.
mkdir -p "$work/libs" "$work/apt/lists" "$work/apt/cache/archives/partial"
printf 'deb [arch=amd64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu/ %s main universe\n' \
  noble noble-updates noble-security > "$work/apt/sources.list"
apt_options=(-o "Dir::Etc::sourcelist=$work/apt/sources.list" -o 'Dir::Etc::sourceparts=-' \
  -o "Dir::State::Lists=$work/apt/lists" -o "Dir::Cache=$work/apt/cache" \
  -o 'Acquire::Retries=0' -o 'Acquire::https::Timeout=20' -o 'Acquire::Languages=none' \
  -o 'Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false' \
  -o 'Acquire::IndexTargets::deb::CNF::DefaultEnabled=false')
packages=(libnss3 libnspr4 libfuse2t64 libnotify4 libxss1 fonts-wqy-zenhei)
if ! (cd "$work/apt" && apt-get "${apt_options[@]}" update && apt-get "${apt_options[@]}" download "${packages[@]}") > "$work/ubuntu-runtime-libs.log" 2>&1; then
  mkdir -p "$output"
  cp "$work/ubuntu-runtime-libs.log" "$output/ubuntu-runtime-libs.log"
  cat "$work/ubuntu-runtime-libs.log" >&2
  exit 1
fi
for package in "$work/apt/"*.deb; do dpkg-deb -x "$package" "$work/libs"; done
export LD_LIBRARY_PATH="$work/libs/usr/lib/x86_64-linux-gnu:$work/libs/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
cat > "$work/fonts.conf" <<EOF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <include>/etc/fonts/fonts.conf</include>
  <dir>$work/libs/usr/share/fonts</dir>
  <cachedir>$work/font-cache</cachedir>
</fontconfig>
EOF
export FONTCONFIG_FILE="$work/fonts.conf"

# Use the pinned Linux Node runtime and verify the official SHASUMS before executing CDP tooling.
node_version=24.11.1
node_archive="node-v${node_version}-linux-x64.tar.xz"
node_origin="https://nodejs.org/dist/v${node_version}"
curl --fail --silent --show-error --location --max-time 180 "$node_origin/$node_archive" -o "$work/$node_archive"
curl --fail --silent --show-error --location --max-time 30 "$node_origin/SHASUMS256.txt" -o "$work/node-shasums.txt"
awk -v file="$node_archive" '$2 == file { print; ++n } END { if (n != 1) exit 1 }' "$work/node-shasums.txt" | (cd "$work" && sha256sum --strict -c -)
tar -xf "$work/$node_archive" -C "$work"
node="$work/node-v${node_version}-linux-x64/bin/node"
"$node" --version
python3 "$sampler" --artifact "$artifact" --sha256 "$sha256" --scenario "$scenario" \
  --output "$output" --duration-seconds "$duration" --warmup-seconds "$warmup" \
  --node-binary "$node" --cdp-sampler "$cdp_sampler"