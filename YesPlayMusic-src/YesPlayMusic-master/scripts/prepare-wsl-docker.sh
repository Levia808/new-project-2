#!/usr/bin/env bash
set -euo pipefail

case ${1:-} in
  --install|--verify) ;;
  '') printf '%s\n' 'Read-only default. Use --install in the Ubuntu WSL terminal to authorize official APT installation via sudo, or --verify afterwards.'; exit 0 ;;
  *) printf '%s\n' 'Expected --install or --verify.' >&2; exit 2 ;;
esac
[[ $# == 1 && $EUID != 0 ]] || { echo 'Run as the regular WSL Ubuntu user, not as root.' >&2; exit 2; }
. /etc/os-release
[[ $ID == ubuntu && ${UBUNTU_CODENAME:-} == noble && $(dpkg --print-architecture) == amd64 && $(cat /proc/1/comm) == systemd ]] || {
  echo 'This entry point is intended for Ubuntu 24.04 amd64 with systemd.' >&2; exit 2;
}
if [[ $1 == --install ]]; then
  for pkg in docker.io docker-compose docker-compose-v2 docker-doc podman-docker containerd runc; do
    if [[ $(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true) == 'install ok installed' ]]; then
      echo "Conflicting package $pkg is present; review it manually. Nothing was removed." >&2; exit 1
    fi
  done
  work=$(mktemp -d -t aria-docker-key.XXXXXXXX)
  echo "APT preparation files: $work"
  curl -fsSL --proto '=https' https://download.docker.com/linux/ubuntu/gpg -o "$work/docker.asc"
  mkdir -m 0700 "$work/gnupg"
  fingerprint=$(gpg --homedir "$work/gnupg" --batch --show-keys --with-colons "$work/docker.asc" | awk -F: '$1=="fpr" && !read_key {print $10; read_key=1}')
  [[ $fingerprint == 9DC858229FC7DD38854AE2D88D81803C0EBFCD88 ]] || { echo 'Unexpected Docker APT key; verify upstream before proceeding.' >&2; exit 1; }
  printf '%s\n' 'Types: deb' 'URIs: https://download.docker.com/linux/ubuntu' 'Suites: noble' 'Components: stable' 'Architectures: amd64' 'Signed-By: /etc/apt/keyrings/docker.asc' > "$work/docker.sources"
  for pair in 'docker.asc:/etc/apt/keyrings/docker.asc' 'docker.sources:/etc/apt/sources.list.d/docker.sources'; do
    from=${pair%%:*} to=${pair#*:}
    if [[ -e $to || -L $to ]]; then
      [[ ! -L $to ]] && cmp -s "$work/$from" "$to" || { echo "Existing $to differs; review it manually." >&2; exit 1; }
    fi
  done
  sudo -v
  sudo install -d -m 0755 /etc/apt/keyrings
  sudo install -m 0644 "$work/docker.asc" /etc/apt/keyrings/docker.asc
  sudo install -m 0644 "$work/docker.sources" /etc/apt/sources.list.d/docker.sources
  sudo apt-get update
  sudo apt-get install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo systemctl start docker
  echo 'Installation completed; run --verify. User groups and Docker contexts were not changed.'
  exit 0
fi

[[ -x /usr/bin/docker && -S /var/run/docker.sock ]] || { echo 'Native CLI or Unix socket unavailable.' >&2; exit 1; }
docker=(env -u DOCKER_HOST -u DOCKER_CONTEXT /usr/bin/docker --host unix:///var/run/docker.sock)
if [[ ! -w /var/run/docker.sock ]]; then
  docker=(sudo "${docker[@]}")
fi
"${docker[@]}" version
[[ $("${docker[@]}" info --format '{{.OSType}}') == linux ]]
"${docker[@]}" compose version
"${docker[@]}" run --rm hello-world
"${docker[@]}" run --rm ubuntu:24.04 cat /etc/os-release
work=$(mktemp -d -t aria-docker-check.XXXXXXXX)
printf '%s' aria-host-ok > "$work/input"
cat > "$work/compose.yaml" <<'YAML'
services:
  probe:
    image: node:24.11.1-bookworm
    network_mode: bridge
    volumes:
      - .:/probe
    command: ['node', '-e', 'const fs=require("node:fs"); if(fs.readFileSync("/probe/input","utf8")!=="aria-host-ok") throw Error("bind read failed"); Promise.all(process.argv.slice(1).map(url=>fetch(url,{signal:AbortSignal.timeout(15000)}).then(r=>{if(!r.ok) throw Error("HTTP "+r.status);}))).then(()=>fs.writeFileSync("/probe/output","aria-container-ok")).catch(error=>{console.error(error);process.exitCode=1;})', 'https://registry.npmjs.org/electron/45.6.1', 'https://pypi.org/pypi/requests/2.28.2/json', 'https://github.com/electron/electron/releases/download/v45.6.1/SHASUMS256.txt']
YAML
"${docker[@]}" compose --file "$work/compose.yaml" run --rm --no-deps probe
[[ $(cat "$work/output") == aria-container-ok ]]
echo 'PASS: WSL native Linux Engine, real containers, Compose, bind I/O and dependency HTTPS.'
