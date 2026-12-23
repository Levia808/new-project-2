# syntax=docker/dockerfile:1.7
ARG ARIA_NODE_IMAGE
FROM ${ARIA_NODE_IMAGE} AS dependencies
WORKDIR /work
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates file fakeroot libarchive-tools dpkg python3 rpm squashfs-tools xz-utils \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
COPY YesPlayMusic-src/YesPlayMusic-master/package.json YesPlayMusic-src/YesPlayMusic-master/package-lock.json ./
RUN npm ci --legacy-peer-deps --no-audit --no-fund
COPY YesPlayMusic-src/YesPlayMusic-master/babel.config.js YesPlayMusic-src/YesPlayMusic-master/vue.config.js ./
COPY YesPlayMusic-src/YesPlayMusic-master/src ./src
COPY YesPlayMusic-src/YesPlayMusic-master/public ./public
COPY YesPlayMusic-src/YesPlayMusic-master/build/icons ./build/icons
COPY YesPlayMusic-src/YesPlayMusic-master/scripts/check-package-inputs.cjs ./scripts/
COPY YesPlayMusic-src/YesPlayMusic-master/tests/v90_20261205_phase2_behavior_check.js \
     YesPlayMusic-src/YesPlayMusic-master/tests/desktop-ipc.test.js \
     YesPlayMusic-src/YesPlayMusic-master/tests/packaged-backend.test.js \
     YesPlayMusic-src/YesPlayMusic-master/tests/local-api-trust.test.js ./tests/
COPY YesPlayMusic-src/YesPlayMusic-master/tests/packaging/test_phase6_qa_isolation.cjs ./tests/packaging/
ENV NODE_OPTIONS=--openssl-legacy-provider
RUN node --test --test-isolation=none tests/v90_20261205_phase2_behavior_check.js tests/desktop-ipc.test.js tests/packaged-backend.test.js tests/local-api-trust.test.js tests/packaging/test_phase6_qa_isolation.cjs

FROM dependencies AS package
ARG ARIA_APPROVED_ELECTRON
RUN node -e 'const actual = require("electron/package.json").version; if (!process.env.ARIA_APPROVED_ELECTRON || actual !== process.env.ARIA_APPROVED_ELECTRON || actual.startsWith("13.")) { throw Error("Electron must match the reviewed, supported version; no candidate build on Electron 13"); }'
# Named context supplies a reviewed x86_64 portable Python tarball (python/ prefix),
# a wheelhouse, and SHA256SUMS for all inputs. No machine-local venv is copied.
COPY --from=runtime / /runtime/
COPY Netease_url-main/ ./Netease_url-main/
RUN cd /runtime && sha256sum --strict -c SHA256SUMS
COPY Netease_url-main/main.py Netease_url-main/qa_path_guard.py Netease_url-main/music_api.py Netease_url-main/music_downloader.py Netease_url-main/qr_login.py Netease_url-main/requirements.txt Netease_url-main/LICENSE ./build/netease-url-backend/Netease_url-main/
COPY Netease_url-main/templates/index.html ./build/netease-url-backend/Netease_url-main/templates/
COPY Netease_url-main/tools/v1_20260623_auto_cookie_login.py Netease_url-main/tools/parse_self_check.py Netease_url-main/tools/allow-python-outbound.ps1 ./build/netease-url-backend/Netease_url-main/tools/
RUN node scripts/check-package-inputs.cjs verify-backend-parity /work/Netease_url-main /work/build/netease-url-backend/Netease_url-main
COPY YesPlayMusic-src/YesPlayMusic-master/tests/packaging/staged-backend-smoke.py \
     YesPlayMusic-src/YesPlayMusic-master/tests/packaging/package-inputs.test.cjs ./tests/packaging/
ARG ARIA_PYTHON_VERSION
RUN dir=/work/build/netease-url-backend/Netease_url-main; \
    (set -C; printf '%s\n' aria-package-build-v1 > .aria-package-build) && \
    mkdir "$dir/.venv" && tar -xzf /runtime/python.tar.gz --strip-components=1 -C "$dir/.venv" && \
    node scripts/check-package-inputs.cjs preflight /work && \
    "$dir/.venv/bin/python3" -I -c 'import os,struct,sys; expected=os.environ.get("ARIA_PYTHON_VERSION"); assert expected == sys.version.split()[0] and struct.calcsize("P")==8, sys.version; print(sys.version)' && \
    "$dir/.venv/bin/python3" -I -m pip --isolated install --no-index --no-deps --only-binary=:all: --find-links /runtime/wheels -r "$dir/requirements.txt" && \
    "$dir/.venv/bin/python3" -I -m pip --isolated check && \
    "$dir/.venv/bin/python3" -I -c 'import aiohttp,certifi,cryptography,flask,PIL,requests,ssl; ssl.create_default_context(cafile=certifi.where())' && \
    "$dir/.venv/bin/python3" -E -s -B -X utf8 /work/tests/packaging/staged-backend-smoke.py "$dir" --desktop
RUN node scripts/check-package-inputs.cjs self-test && \
    node --test tests/packaging/package-inputs.test.cjs && \
    node scripts/check-package-inputs.cjs preflight /work && \
    node node_modules/@vue/cli-service/bin/vue-cli-service.js electron:build --linux deb AppImage --x64 --publish never && \
    mkdir /out && cp dist_electron/*.deb dist_electron/*.AppImage /out/ && \
    for artifact in /out/*.deb /out/*.AppImage; do node scripts/check-package-inputs.cjs verify-artifact "$artifact" || exit 1; done && \
    cd /out && sha256sum *.deb *.AppImage > SHA256SUMS.txt

FROM scratch AS artifacts
COPY --from=package /out/ /
