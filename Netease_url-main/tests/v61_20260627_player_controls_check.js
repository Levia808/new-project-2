const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const htmlPaths = [
    ['source template', path.join(root, 'templates', 'index.html')],
    ['packaged template', path.join(root, 'dist', 'win-unpacked', 'resources', 'app', 'templates', 'index.html')],
];

function fail(message) {
    console.error(message);
    process.exit(1);
}

function readHtml(filePath, label) {
    if (!fs.existsSync(filePath)) {
        fail(`${label} is missing: ${filePath}`);
    }
    return fs.readFileSync(filePath, 'utf8');
}

function mustInclude(html, text, label, fileLabel) {
    if (!html.includes(text)) {
        fail(`${fileLabel}: ${label} is missing: ${text}`);
    }
}

function mustNotInclude(html, text, label, fileLabel) {
    if (html.includes(text)) {
        fail(`${fileLabel}: ${label} should be removed: ${text}`);
    }
}

function cssRule(html, selector) {
    const start = html.indexOf(`${selector} {`);
    if (start < 0) {
        return '';
    }
    const end = html.indexOf('\n        }', start);
    return html.slice(start, end < 0 ? undefined : end);
}

function validatePlayer(html, fileLabel) {
    mustInclude(html, 'id="song-like-toggle"', 'Like button', fileLabel);
    mustInclude(html, 'id="player-download-btn"', 'Download button', fileLabel);
    mustInclude(html, 'id="player-play-toggle"', 'Mini play toggle', fileLabel);
    mustInclude(html, 'id="now-art-wrap" role="button" tabindex="0"', 'Artwork fullscreen trigger', fileLabel);
    mustInclude(html, 'id="fullscreen-prev-btn"', 'Fullscreen previous button', fileLabel);
    mustInclude(html, 'id="fullscreen-play-toggle-btn"', 'Fullscreen play toggle', fileLabel);
    mustInclude(html, 'id="fullscreen-next-btn"', 'Fullscreen next button', fileLabel);
    mustInclude(html, 'class="local-player-art"', 'Shared player artwork', fileLabel);
    mustInclude(html, 'class="local-play-btn"', 'Local play button', fileLabel);
    mustInclude(html, 'function getCurrentSongId(', 'Song id resolver', fileLabel);
    mustInclude(html, 'function blobToText(', 'Blob text helper', fileLabel);
    mustInclude(html, 'function togglePlayerPlayback(', 'Unified playback toggle', fileLabel);
    mustInclude(html, 'function syncQueueControls(', 'Unified queue control sync', fileLabel);
    mustInclude(html, "$('#song-like-toggle').on('click'", 'Like click binding', fileLabel);
    mustInclude(html, "$('#player-download-btn').on('click'", 'Download click binding', fileLabel);
    mustInclude(html, "$('#player-play-toggle').on('click'", 'Mini play click binding', fileLabel);
    mustInclude(html, "$('#now-art-wrap').on('click'", 'Artwork fullscreen click binding', fileLabel);
    mustInclude(html, "$('#now-art-wrap').on('keydown'", 'Artwork fullscreen keyboard binding', fileLabel);
    mustInclude(html, "$('#fullscreen-prev-btn').on('click'", 'Fullscreen previous binding', fileLabel);
    mustInclude(html, "$('#fullscreen-play-toggle-btn').on('click'", 'Fullscreen play binding', fileLabel);
    mustInclude(html, "$('#fullscreen-next-btn').on('click'", 'Fullscreen next binding', fileLabel);
    mustInclude(html, "$('#mini-progress-track').on('pointerdown'", 'Mini progress drag binding', fileLabel);
    mustInclude(html, 'let miniProgressSeekPointerId = null;', 'Mini progress pointer session state', fileLabel);
    mustInclude(html, 'function beginProgressSeek(element, event, kind)', 'Unified progress seek start', fileLabel);
    mustInclude(html, 'function endProgressSeek(kind, event)', 'Unified progress seek cleanup', fileLabel);
    mustInclude(html, "$('#mini-progress-track').on('lostpointercapture'", 'Mini progress lost capture cleanup', fileLabel);
    mustInclude(html, 'if (miniProgressSeekPointerId === null)', 'Mini progress drag render guard', fileLabel);
    mustInclude(html, "$('#player-volume-range').on('input change'", 'Volume input binding', fileLabel);
    mustInclude(html, "$('#player-prev-btn, #fullscreen-prev-btn')", 'Previous buttons share queue state', fileLabel);
    mustInclude(html, "$('#player-next-btn, #fullscreen-next-btn')", 'Next buttons share queue state', fileLabel);
    mustInclude(html, "xhr.open('POST', '/download'", 'Backend download request', fileLabel);
    mustInclude(html, "xhr.responseType = 'blob'", 'Download blob response', fileLabel);
    mustInclude(html, ".prop('disabled', !hasUrl)", 'Download disabled sync', fileLabel);
    mustInclude(html, "setLoading(button, true,", 'Download loading state', fileLabel);
    mustInclude(html, "toggleClass('is-liked'", 'Like state sync', fileLabel);
    mustInclude(html, "attr('aria-pressed'", 'Pressed state sync', fileLabel);
    mustInclude(html, '.quick-actions {\n            position: static;', 'Stable player action layout', fileLabel);
    mustInclude(html, 'height: 112px;', 'Compact bottom player height', fileLabel);
    mustInclude(html, 'grid-template-columns: minmax(220px, 300px) minmax(480px, 660px) minmax(150px, 220px);', 'Three-zone bottom player layout', fileLabel);
    mustInclude(html, 'justify-content: center;', 'Centered bottom player layout', fileLabel);
    mustInclude(html, '.quick-actions {\n            position: static;\n            min-width: 0;\n            width: 100%;\n            display: grid;', 'Centered player action cluster', fileLabel);
    mustInclude(html, 'grid-column: 2;', 'Player action cluster fixed to center column', fileLabel);
    mustInclude(html, '.player-control-row {\n            display: flex;', 'Single-row like/download and transport cluster', fileLabel);
    mustInclude(html, '.quick-actions .transport-btn {\n            width: 38px;', 'Compact transport control size', fileLabel);
    mustInclude(html, '.quick-actions .transport-toggle {\n            border: 0;\n            width: 48px;', 'Compact play control size', fileLabel);
    mustInclude(html, '.quick-actions .transport-prev.is-bounce svg,\n        .quick-actions .transport-next.is-bounce svg {\n            animation: player-step-fill .5s;', 'Previous/next buttons use non-offset animation', fileLabel);
    mustInclude(html, '@keyframes player-step-fill', 'Previous/next animation keyframes', fileLabel);
    mustInclude(html, 'transform: translate(-50%, -50%) rotate(-180deg) scale(0);', 'Play/pause centered animation keyframes', fileLabel);
    mustInclude(html, '.player-download-btn {\n            width: 38px;', 'Compact download control size', fileLabel);
    mustInclude(html, '.player-side-actions {\n            position: static;', 'Stable like/download layout', fileLabel);
    mustInclude(html, '.player-center-block {\n            position: static;', 'Stable transport layout', fileLabel);
    mustInclude(html, '.player-tools {\n            position: static;', 'Stable volume layout', fileLabel);
    mustInclude(html, 'grid-column: 3;', 'Volume controls fixed to right column', fileLabel);
    mustInclude(html, '.art-wrap:hover,\n        .art-wrap:focus-visible', 'Artwork hover/focus motion', fileLabel);
    mustNotInclude(html, 'id="fullscreen-player-btn"', 'Old fullscreen button', fileLabel);
    mustNotInclude(html, "$('#fullscreen-player-btn').on('click'", 'Old fullscreen button binding', fileLabel);
    mustNotInclude(html, '.player-fullscreen-btn', 'Old fullscreen button CSS', fileLabel);
    mustNotInclude(html, 'let miniProgressSeeking = false;', 'Old mini progress boolean state', fileLabel);
    mustNotInclude(html, 'let fullscreenProgressSeeking = false;', 'Old fullscreen progress boolean state', fileLabel);

    if (html.includes("text(playing ? '||' : '>')")) {
        fail(`${fileLabel}: old text-placeholder playback control should not be present`);
    }

    const setTopStart = html.indexOf('function setTopPlayerState(');
    const setTopEnd = html.indexOf('function syncQueueControls(', setTopStart);
    const setTopBody = html.slice(setTopStart, setTopEnd);
    if (setTopBody.includes("$('#player-prev-btn, #player-next-btn')")) {
        fail(`${fileLabel}: mini previous/next buttons must not be enabled directly from playback state`);
    }

    const quickActionsStart = html.indexOf('<div class="quick-actions">');
    const playerToolsStart = html.indexOf('<div class="player-tools"', quickActionsStart);
    const miniPlayerEnd = html.indexOf('</aside>', quickActionsStart);
    if (quickActionsStart < 0 || playerToolsStart < 0 || miniPlayerEnd < 0) {
        fail(`${fileLabel}: player action structure is incomplete`);
    }
    const quickActionsClose = html.lastIndexOf('</div>', playerToolsStart);
    if (quickActionsClose < quickActionsStart || playerToolsStart > miniPlayerEnd) {
        fail(`${fileLabel}: volume controls must stay in the right player column`);
    }

    for (const selector of ['.quick-actions', '.player-side-actions', '.player-center-block', '.player-tools']) {
        const rule = cssRule(html, selector);
        if (!rule) {
            fail(`${fileLabel}: missing ${selector} CSS rule`);
        }
        if (/position:\s*absolute/.test(rule) || /left:\s*calc\(50%/.test(rule) || /translate\(-\d+px/.test(rule)) {
            fail(`${fileLabel}: ${selector} must not use absolute offset positioning`);
        }
    }

    for (const oldOffset of ['translate(-360px', 'translate(-330px', 'left: calc(50%']) {
        if (html.includes(oldOffset)) {
            fail(`${fileLabel}: stale bottom-player offset remains: ${oldOffset}`);
        }
    }

    const defaultShellWidth = 1440;
    const defaultSidebarWidth = 258;
    const defaultPlayerPaddingX = 68;
    const defaultNowCardMin = 220;
    const defaultActionMin = 480 + 150 + (24 * 2);
    const defaultNeeded = defaultNowCardMin + defaultActionMin;
    const defaultAvailable = defaultShellWidth - defaultSidebarWidth - defaultPlayerPaddingX;
    if (defaultNeeded > defaultAvailable) {
        fail(`${fileLabel}: default player layout budget overflows: need ${defaultNeeded}px, have ${defaultAvailable}px`);
    }

    const mediumShellWidth = 1180;
    const mediumSidebarWidth = 212;
    const mediumPlayerPaddingX = 48;
    const mediumNowCardMin = 190;
    const mediumActionMin = 82 + 320 + 128 + (14 * 3);
    const mediumNeeded = mediumNowCardMin + mediumActionMin;
    const mediumAvailable = mediumShellWidth - mediumSidebarWidth - mediumPlayerPaddingX;
    if (mediumNeeded > mediumAvailable) {
        fail(`${fileLabel}: medium player layout budget overflows: need ${mediumNeeded}px, have ${mediumAvailable}px`);
    }

    const compactShellWidth = 1060;
    const compactSidebarWidth = 212;
    const compactPlayerPaddingX = 36;
    const compactNowCardMin = 172;
    const compactActionMin = 74 + 280 + 104 + (12 * 3);
    const compactNeeded = compactNowCardMin + compactActionMin;
    const compactAvailable = compactShellWidth - compactSidebarWidth - compactPlayerPaddingX;
    if (compactNeeded > compactAvailable) {
        fail(`${fileLabel}: compact player layout budget overflows: need ${compactNeeded}px, have ${compactAvailable}px`);
    }
}

const loaded = htmlPaths.map(([label, filePath]) => [label, filePath, readHtml(filePath, label)]);
for (const [label, , html] of loaded) {
    validatePlayer(html, label);
}

const source = loaded[0][2];
const packaged = loaded[1][2];
if (source !== packaged) {
    fail('source template and packaged template must stay in sync');
}

console.log('player_controls_check: pass');
