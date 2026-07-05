const http = require('http');

const port = Number(process.env.ELECTRON_PORT || 51230);
const baseUrl = `http://127.0.0.1:${port}`;

function fail(message) {
    console.error(message);
    process.exit(1);
}

function requestText(pathname, timeoutMs = 8000) {
    return new Promise((resolve, reject) => {
        const req = http.get(`${baseUrl}${pathname}`, { timeout: timeoutMs }, (res) => {
            const chunks = [];
            res.on('data', (chunk) => chunks.push(chunk));
            res.on('end', () => {
                resolve({
                    statusCode: res.statusCode,
                    body: Buffer.concat(chunks).toString('utf8'),
                });
            });
        });
        req.on('timeout', () => {
            req.destroy();
            reject(new Error(`Request timed out: ${pathname}`));
        });
        req.on('error', reject);
    });
}

function mustInclude(html, text, label) {
    if (!html.includes(text)) {
        fail(`runtime page missing ${label}: ${text}`);
    }
}

async function main() {
    const health = await requestText('/health');
    if (health.statusCode !== 200) {
        fail(`runtime health returned ${health.statusCode}`);
    }

    const version = await requestText('/api/runtime/version');
    if (version.statusCode !== 200 || !version.body.includes('v40_20260627_homefeed_content_expand')) {
        fail(`runtime version check failed: ${version.statusCode}`);
    }

    const page = await requestText('/');
    if (page.statusCode !== 200) {
        fail(`runtime page returned ${page.statusCode}`);
    }
    const html = page.body;

    mustInclude(html, '.quick-actions {\n            position: static;', 'stable player layout');
    mustInclude(html, 'height: 112px;', 'v57-derived compact player height');
    mustInclude(html, 'grid-template-columns: minmax(220px, 300px) minmax(480px, 660px) minmax(150px, 220px);', 'three-zone bottom player layout');
    mustInclude(html, 'justify-content: center;', 'centered bottom player layout');
    mustInclude(html, '.quick-actions {\n            position: static;\n            min-width: 0;\n            width: 100%;\n            display: grid;', 'centered action cluster');
    mustInclude(html, '.player-control-row {\n            display: flex;', 'like/download and transport share one row');
    mustInclude(html, 'function syncQueueControls()', 'queue control sync function');
    mustInclude(html, "$('#player-prev-btn, #fullscreen-prev-btn')", 'shared previous queue state');
    mustInclude(html, "$('#player-next-btn, #fullscreen-next-btn')", 'shared next queue state');
    mustInclude(html, "$('#song-like-toggle').on('click'", 'like click binding');
    mustInclude(html, "$('#player-play-toggle').on('click'", 'play click binding');
    mustInclude(html, 'id="now-art-wrap" role="button" tabindex="0" aria-label="打开全屏播放"', 'artwork fullscreen trigger');
    mustInclude(html, "$('#now-art-wrap').on('click'", 'artwork fullscreen click binding');
    mustInclude(html, '.art-wrap:hover,\n        .art-wrap:focus-visible', 'artwork hover/focus motion');
    mustInclude(html, "$('#mini-progress-track').on('pointerdown'", 'mini progress drag binding');
    mustInclude(html, 'let miniProgressSeekPointerId = null;', 'mini progress pointer session state');
    mustInclude(html, 'function beginProgressSeek(element, event, kind)', 'progress seek session start');
    mustInclude(html, 'function endProgressSeek(kind, event)', 'progress seek session cleanup');
    mustInclude(html, "$('#mini-progress-track').on('lostpointercapture'", 'mini progress lost capture cleanup');
    mustInclude(html, "$('#player-volume-range').on('input change'", 'volume binding');

    for (const stale of ['translate(-360px', 'translate(-330px', 'left: calc(50%', "$('#player-prev-btn, #player-next-btn')", 'id="fullscreen-player-btn"', "$('#fullscreen-player-btn').on('click'", 'let miniProgressSeeking = false;', 'let fullscreenProgressSeeking = false;']) {
        if (html.includes(stale)) {
            fail(`runtime page still contains stale player pattern: ${stale}`);
        }
    }

    console.log('player_runtime_check: pass');
}

main().catch((error) => fail(error.message));
