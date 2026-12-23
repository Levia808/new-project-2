#!/usr/bin/env bash
# Non-root WSLg supplement. DEB extraction is not a dpkg/system installation.
set -euo pipefail

# Disabled after the Phase 6A isolation incident. This legacy runner shares the
# WSLg host session and can reach host-local profiles/services; it is not an
# acceptable clean-install or GUI acceptance environment.
echo 'BLOCKED: legacy WSLg artifact GUI smoke is disabled pending independent QA isolation.' >&2
exit 78
umask 077
[[ $# == 2 && $(id -u) != 0 && -n ${DISPLAY:-} ]] || {
  echo 'Usage: wsl-artifact-smoke.sh <phase5-release-dir> <new-output-dir>' >&2; exit 2;
}
release=$(realpath "$1") output=$2
cd "$release"
sha256sum --strict -c checksums/SHA256SUMS.txt
mkdir "$output"
output=$(realpath "$output")
work=$(mktemp -d "$HOME/.aria-wsl-artifact.XXXXXXXX")
printf 'Isolated WSL workspace: %s\n' "$work"
[[ $(stat -f -c %T "$work") == ext2/ext3 ]]
node_version=24.11.1
node_archive=node-v${node_version}-linux-x64.tar.xz
node_origin=https://nodejs.org/dist/v${node_version}
(
  cd "$work"
  curl -fsSL --proto '=https' --max-time 180 "$node_origin/$node_archive" -o "$node_archive"
  curl -fsSL --proto '=https' --max-time 30 "$node_origin/SHASUMS256.txt" -o node-shasums.txt
  awk -v file="$node_archive" '$2 == file { print; ++n } END { if (n != 1) exit 1 }' node-shasums.txt | sha256sum --strict -c -
  tar -xf "$node_archive"
)
node="$work/node-v${node_version}-linux-x64/bin/node"
entry_dir=$(dirname "$(realpath "$0")")
deb=$(find "$release/linux" -maxdepth 1 -name '*.deb' -type f)
appimage=$(find "$release/linux" -maxdepth 1 -name '*.AppImage' -type f)
[[ -f $deb && -f $appimage ]]
dpkg-deb -f "$deb" Package Version Architecture Depends | tee "$output/deb-metadata.txt"
mkdir "$work/deb" "$work/libs" "$work/apt" "$work/apt/lists" "$work/apt/cache"
dpkg-deb -x "$deb" "$work/deb"
cp "$appimage" "$work/Aria.AppImage"
chmod u+x "$work/Aria.AppImage"
stat -c '%a %n' "$work/deb/usr/share/applications/aria.desktop" | tee "$output/deb-desktop-mode.txt"
# Signed Ubuntu archives, package downloads only; do not modify the WSL rootfs package state.
for suite in noble noble-updates noble-security; do
  printf 'deb [arch=amd64 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu/ %s main universe\n' "$suite"
done > "$work/apt/sources.list"
apt_options=(-o "Dir::Etc::sourcelist=$work/apt/sources.list" -o 'Dir::Etc::sourceparts=-' -o "Dir::State::Lists=$work/apt/lists" -o "Dir::Cache=$work/apt/cache" -o 'Acquire::Retries=0' -o 'Acquire::https::Timeout=20' -o 'Acquire::Languages=none' -o 'Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false' -o 'Acquire::IndexTargets::deb::CNF::DefaultEnabled=false')
packages=(libnss3 libnspr4 libfuse2t64 libnotify4 libxss1 fonts-wqy-zenhei)
if [[ -n ${ARIA_AUDIO_FIXTURES:-} ]]; then packages+=(pulseaudio-utils); fi
(cd "$work/apt" && apt-get "${apt_options[@]}" update && apt-get "${apt_options[@]}" download "${packages[@]}") > "$output/ubuntu-runtime-libs.log" 2>&1
for file in "$work/apt/"*.deb; do dpkg-deb -x "$file" "$work/libs"; done
export LD_LIBRARY_PATH="$work/libs/usr/lib/x86_64-linux-gnu:$work/libs/lib/x86_64-linux-gnu"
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
if ss -H -ltn '( sport = :27232 or sport = :51230 )' | grep -q .; then
  echo 'Aria ports already in use in WSL; existing processes were not touched.' >&2; exit 1
fi
if [[ -n ${ARIA_AUDIO_FIXTURES:-} ]]; then
  pactl="$work/libs/usr/bin/pactl"
  export ARIA_PAREC="$work/libs/usr/bin/parec"
  export PULSE_SINK="aria_phase5_$$$RANDOM"
  previous_sink=$("$pactl" get-default-sink)
  module=$("$pactl" load-module module-null-sink "sink_name=$PULSE_SINK" rate=48000 channels=1)
  [[ $module =~ ^[0-9]+$ ]]
  trap '"$pactl" unload-module "$module"' EXIT
  [[ $("$pactl" get-default-sink) == "$previous_sink" ]] || {
    echo 'Dedicated sink unexpectedly became default; aborting the audio test.' >&2; exit 1;
  }
fi
# Mark AppImage standard-launch and extraction independently.
launch() {
  local label=$1 executable=$2
  local -a overrides=()
  if [[ $label == appimage-extracted ]]; then overrides+=("APPDIR=$(dirname "$executable")"); fi
  local isolated="$work/$label" pid probe_status=0 exit_status=0
  mkdir -p "$isolated/"{profile,config,cache,data}
  env -u APPDIR -u APPIMAGE "${overrides[@]}" XDG_CONFIG_HOME="$isolated/config" XDG_CACHE_HOME="$isolated/cache" XDG_DATA_HOME="$isolated/data" \
    "$executable" --user-data-dir="$isolated/profile" --remote-debugging-port=0 --enable-logging=stderr > "$output/$label-app.log" 2>&1 &
  pid=$!
  "$node" "$entry_dir/wsl-packaged-probe.cjs" "$isolated/profile" "$output" "$label" "$pid" > "$output/$label-probe.log" 2>&1 || probe_status=$?
  for _ in {1..30}; do kill -0 "$pid" 2>/dev/null || break; sleep .1; done
  if kill -0 "$pid" 2>/dev/null; then kill -TERM "$pid"; fi
  wait "$pid" || exit_status=$?
  printf '%s probe=%s process_exit=%s\n' "$label" "$probe_status" "$exit_status" | tee -a "$output/launch-results.txt"
  # Do not hide a child that outlives this run, and do not kill unrelated processes.
  if ss -H -ltn '( sport = :27232 or sport = :51230 )' | grep -q .; then
    echo "$label: an application listener remained after quit" | tee -a "$output/launch-results.txt"; return 1;
  fi
}
launch deb-extracted "$work/deb/opt/Aria/aria"
launch appimage-standard "$work/Aria.AppImage"
if ! grep -q 'PASS: packaged GUI' "$output/appimage-standard-probe.log"; then
  if (cd "$work" && ./Aria.AppImage --appimage-extract) > "$output/appimage-extract.log" 2>&1; then
    launch appimage-extracted "$work/squashfs-root/AppRun"
  fi
fi
if grep -qv 'probe=0 process_exit=0' "$output/launch-results.txt"; then exit 1; fi
