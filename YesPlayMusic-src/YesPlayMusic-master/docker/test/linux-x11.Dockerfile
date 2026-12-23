ARG UBUNTU_IMAGE=ubuntu:24.04
FROM ${UBUNTU_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends \
    dbus-x11 file libasound2t64 libfuse2t64 libgbm1 libgtk-3-0t64 libnotify4 libnss3 libsecret-1-0 libxss1 xdg-utils \
    procps x11-apps imagemagick pulseaudio pulseaudio-utils xauth xdotool x11-utils xvfb && \
    apt-get clean && rm -rf /var/lib/apt/lists/* && useradd -m -s /bin/bash aria-test
COPY scripts/installed-smoke.sh /usr/local/bin/installed-smoke
RUN chmod 0755 /usr/local/bin/installed-smoke
ENTRYPOINT ["/usr/local/bin/installed-smoke"]
