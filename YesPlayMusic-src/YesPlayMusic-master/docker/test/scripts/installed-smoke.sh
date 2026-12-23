#!/bin/bash
set -Eeuo pipefail
umask 077
artifact="${ARIA_ARTIFACT:?Set ARIA_ARTIFACT to the filename}"
[[ "$artifact" != */* && "$artifact" != .* ]]
[[ "${ARIA_SHA256:-}" =~ ^[[:xdigit:]]{64}$ ]]
file="/artifacts/$artifact"
printf '%s  %s\n' "$ARIA_SHA256" "$file" | sha256sum --strict -c -
format="${ARIA_FORMAT:-deb}"
case "$format" in
  deb)
    [[ "$artifact" == *.deb ]]
    package="$(dpkg-deb -f "$file" Package)"
    [[ "$package" == aria && "$(dpkg-deb -f "$file" Architecture)" == amd64 ]]
    apt-get install --no-install-recommends -y "$file"
    exe=''
    desktop=''
    while IFS= read -r package_path; do
      [[ -z "$exe" && "$package_path" =~ ^/(opt/[^/]+|usr/bin)/aria$ ]] && exe="$package_path"
      [[ -z "$desktop" && "$package_path" =~ ^/usr/share/applications/[^/]+\.desktop$ ]] && desktop="$package_path"
    done < <(dpkg -L "$package")
    test -x "$exe"
    test -s "$desktop"
    ;;
  appimage|appimage-extract)
    [[ "$artifact" == *.AppImage ]]
    exe=/home/aria-test/Aria.AppImage
    install -m0755 "$file" "$exe"

    ;;
  *) printf 'Unknown ARIA_FORMAT: %s\n' "$format" >&2; exit 2 ;;
esac

run_id="phase6-$(date -u +%Y%m%d%H%M%S)-$$"
qa_root="/home/aria-test/qa/$run_id"
evidence=/tmp/aria-qa-evidence
install -d -o aria-test -g aria-test -m 0700 "$qa_root" "$qa_root/home" "$qa_root/config" "$qa_root/data" \
  "$qa_root/cache" "$qa_root/state" "$qa_root/runtime" "$qa_root/temp" "$evidence"
printf '{"schema":1,"runId":"%s"}\n' "$run_id" > "$qa_root/.aria-qa-run"
chown aria-test:aria-test "$qa_root/.aria-qa-run"
chmod 0600 "$qa_root/.aria-qa-run"

launch_env=()
if [[ "$format" == appimage-extract ]]; then launch_env+=(APPIMAGE_EXTRACT_AND_RUN=1); fi
status=0
runuser -u aria-test -- env -i \
  PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
  LANG=C.UTF-8 LC_ALL=C.UTF-8 \
  HOME="$qa_root/home" TMPDIR="$qa_root/temp" \
  XDG_CONFIG_HOME="$qa_root/config" XDG_DATA_HOME="$qa_root/data" \
  XDG_CACHE_HOME="$qa_root/cache" XDG_STATE_HOME="$qa_root/state" \
  XDG_RUNTIME_DIR="$qa_root/runtime" \
  ARIA_QA_MODE=1 ARIA_QA_RUN_ID="$run_id" ARIA_QA_ROOT="$qa_root" \
  ARIA_QA_EVIDENCE_DIR="$evidence" ARIA_EXE="$exe" "${launch_env[@]}" \
  xvfb-run -a -s '-screen 0 1366x768x24' dbus-run-session -- bash -euc '
    set -o pipefail
    app_pid=""
    terminate_app() {
      [[ -n "$app_pid" ]] || return 0
      kill -TERM -- "-$app_pid" 2>/dev/null || true
      for _ in $(seq 1 10); do
        if ! kill -0 -- "-$app_pid" 2>/dev/null; then
          wait "$app_pid" 2>/dev/null || true
          app_pid=""
          return 0
        fi
        sleep 1
      done
      echo "FAIL: Aria process group survived SIGTERM" >&2
      kill -KILL -- "-$app_pid" 2>/dev/null || true
      wait "$app_pid" 2>/dev/null || true
      app_pid=""
      return 1
    }
    cleanup() {
      terminate_app || true
      pulseaudio --kill 2>/dev/null || true
    }
    trap cleanup EXIT
    mkdir -p "$XDG_RUNTIME_DIR/pulse"
    pulseaudio --start --exit-idle-time=-1 --daemonize=yes
    export PULSE_SERVER="unix:$XDG_RUNTIME_DIR/pulse/native"
    pactl load-module module-null-sink sink_name=aria_test >/dev/null
    log="$ARIA_QA_ROOT/temp/main.log"
    setsid --wait "$ARIA_EXE" > "$log" 2>&1 &
    app_pid=$!
    check_process_security() {
      local pending=("$app_pid") pid child args
      while ((${#pending[@]})); do
        pid=${pending[0]}; pending=("${pending[@]:1}")
        [[ -r "/proc/$pid/cmdline" ]] || continue
        args=$(tr "\\0" " " < "/proc/$pid/cmdline")
        case " $args " in
          *" --no-sandbox "*|*" --disable-gpu-sandbox "*|*" --disable-web-security "*)
            echo "FAIL: Electron security bypass switch in process $pid" >&2; return 1 ;;
        esac
        while read -r child; do [[ -n "$child" ]] && pending+=("$child"); done < <(ps --no-headers --ppid "$pid" -o pid=)
      done
    }
    window_for_tree() {
      local parent=$1 depth=$2 child
      if xdotool search --onlyvisible --pid "$parent" --name "Aria" >/dev/null 2>&1; then return 0; fi
      (( depth < 6 )) || return 1
      while read -r child; do
        if [[ -n "$child" ]] && window_for_tree "$child" "$((depth + 1))"; then return 0; fi
      done < <(ps --no-headers --ppid "$parent" -o pid=)
      return 1
    }
    for i in $(seq 1 60); do
      kill -0 "$app_pid" || { echo "FAIL: Aria exited before mapping its window" >&2; exit 1; }
      if window_for_tree "$app_pid" 0; then
        check_process_security
        xwd -root -silent -out "$ARIA_QA_EVIDENCE_DIR/$ARIA_QA_RUN_ID.xwd"
        terminate_app
        pulseaudio --kill 2>/dev/null || true
        trap - EXIT
        printf "PASS: installed Aria window mapped; run=%s uid=%s\n" "$ARIA_QA_RUN_ID" "$(id -u)"
        printf "PASS: packaged Electron QA path guard initialized under %s\n" "$ARIA_QA_ROOT"
        printf "PASS: Xvfb, private D-Bus, and PulseAudio null sink initialized\n"
        printf "NOT RUN: online account, audio-content, playback, desktop MPRIS, and long-run acceptance\n"
        exit 0
      fi
      sleep 1
    done
    echo "FAIL: no mapped Aria window before timeout" >&2
    exit 1
  ' || status=$?
if [[ $status -ne 0 ]]; then
  echo '--- isolated Aria log (redacted) ---' >&2
  if [[ -f "$qa_root/temp/main.log" ]]; then
    sed -E -e 's/(cookie|token|authorization|set-cookie)([^[:space:]]*[=:][[:space:]]*)[^[:space:],;]+/\1\2[REDACTED]/Ig' \
      "$qa_root/temp/main.log" | tail -n 100 >&2
  fi
  echo '--- isolated processes ---' >&2
  ps -ww -u aria-test -o pid,ppid,args= >&2 || true
fi
if [[ "$format" == deb ]]; then
  apt-get -y remove "$package"
  test ! -e "$exe"
  echo 'PASS: package executable removed'
fi
printf 'QA run: %s\n' "$run_id"
printf 'Artifact mode: %s\n' "$format"
exit "$status"