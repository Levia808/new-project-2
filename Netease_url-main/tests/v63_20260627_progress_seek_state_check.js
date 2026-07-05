const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const htmlPath = path.join(root, 'templates', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');

function fail(message) {
    console.error(message);
    process.exit(1);
}

function mustInclude(text, label) {
    if (!html.includes(text)) {
        fail(`${label} is missing: ${text}`);
    }
}

function mustNotInclude(text, label) {
    if (html.includes(text)) {
        fail(`${label} should not remain: ${text}`);
    }
}

mustInclude('let fullscreenProgressSeekPointerId = null;', 'fullscreen pointer session state');
mustInclude('let miniProgressSeekPointerId = null;', 'mini pointer session state');
mustInclude('function getPointerIdFromEvent(event)', 'pointer id helper');
mustInclude('function eventMatchesPointer(event, pointerId)', 'pointer session matcher');
mustInclude('function beginProgressSeek(element, event, kind)', 'seek begin helper');
mustInclude('function endProgressSeek(kind, event)', 'seek cleanup helper');
mustInclude("beginProgressSeek(this, event, 'mini');", 'mini seek begins on pointerdown');
mustInclude('applyMiniProgressSeek(event);', 'mini pointerdown seeks immediately');
mustInclude("$(document).on('pointerup pointercancel'", 'document-level seek cleanup');
mustInclude("$('#mini-progress-track').on('lostpointercapture'", 'mini lost pointer capture cleanup');
mustInclude("$('#fullscreen-progress').on('lostpointercapture'", 'fullscreen lost pointer capture cleanup');
mustInclude('if (miniProgressSeekPointerId === null)', 'player progress update guarded while dragging');
mustInclude('setMiniPlaybackProgress(target, player.audio.duration);', 'drag position updates mini UI');
mustInclude('seekPlayerTo(target);', 'drag position seeks audio');
mustNotInclude('let miniProgressSeeking = false;', 'old mini boolean seek state');
mustNotInclude('let fullscreenProgressSeeking = false;', 'old fullscreen boolean seek state');

const beginIndex = html.indexOf('function beginProgressSeek(element, event, kind)');
const endIndex = html.indexOf('function endProgressSeek(kind, event)');
const pointerDownIndex = html.indexOf("$('#mini-progress-track').on('pointerdown'");
const pointerMoveIndex = html.indexOf("$(document).on('pointermove'");
const pointerCleanupIndex = html.indexOf("$(document).on('pointerup pointercancel'");
const playerStateIndex = html.indexOf("$('#aplayer').on('local-player-state'");

if ([beginIndex, endIndex, pointerDownIndex, pointerMoveIndex, pointerCleanupIndex, playerStateIndex].some((index) => index < 0)) {
    fail('progress seek state machine order cannot be verified');
}
if (!(beginIndex < pointerDownIndex && endIndex < pointerCleanupIndex && pointerDownIndex < pointerMoveIndex && pointerMoveIndex < pointerCleanupIndex && pointerCleanupIndex < playerStateIndex)) {
    fail('progress seek state machine must be defined before use and cleaned before player-state sync');
}

console.log('progress_seek_state_check: pass');
