const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

[
  '<div class="detail-card-title">Motion</div>',
  'data-motion-pref="enabled"',
  'data-motion-pref="page"',
  'data-motion-pref="content"',
  'data-motion-pref="player"',
  'data-motion-pref="artwork"',
  'netease_motion_preferences_v1',
  'function readMotionPreferences()',
  'function applyMotionPreferences()',
  'function syncMotionControls()',
  'function setMotionPreference(key, enabled)',
  'function triggerMotionClass(className, enabled)',
  "document.body.dataset.motion = motionPreferences.enabled ? 'full' : 'off';",
  'document.body.dataset.motionPage',
  'document.body.dataset.motionContent',
  'document.body.dataset.motionPlayer',
  'document.body.dataset.motionArtwork',
  "triggerMotionClass('is-mode-switching', motionPreferences.page);",
  "triggerMotionClass('is-result-switching', motionPreferences.content);",
  "$(document).on('change', '[data-motion-pref]'",
  'syncMotionControls();',
  '@keyframes premiumPageIn',
  '@keyframes premiumContentIn',
  'body[data-motion="off"]',
  'body[data-motion-player="off"]',
  'body[data-motion-artwork="off"]',
  "shell.classList.remove('is-mode-switching', 'is-result-switching');",
  'is-motion-toggle-updating',
].forEach((needle) => {
  if (!html.includes(needle)) {
    fail(`missing motion settings marker: ${needle}`);
  }
});

const settingsStart = html.indexOf('<div id="settings-area"');
const settingsEnd = html.indexOf('<div id="playlist-area"', settingsStart);
if (settingsStart < 0 || settingsEnd < 0) {
  fail('settings area was not found');
}

const settingsHtml = html.slice(settingsStart, settingsEnd);
const motionStart = settingsHtml.indexOf('<div class="detail-card-title">Motion</div>');
if (motionStart < 0) {
  fail('motion settings card was not found inside settings area');
}

const motionHtml = settingsHtml.slice(motionStart);
const controlOrder = [
  'data-motion-pref="enabled"',
  'data-motion-pref="page"',
  'data-motion-pref="content"',
  'data-motion-pref="player"',
  'data-motion-pref="artwork"',
].map((needle) => motionHtml.indexOf(needle));

if (controlOrder.some((index) => index < 0)) {
  fail('motion settings controls are incomplete');
}

for (let index = 1; index < controlOrder.length; index += 1) {
  if (controlOrder[index] <= controlOrder[index - 1]) {
    fail('motion settings control order is not stable');
  }
}

const disabledLogic = /input\.disabled\s*=\s*key !== 'enabled' && !motionPreferences\.enabled;/.test(html);
if (!disabledLogic) {
  fail('sub motion toggles must be disabled when the master switch is off');
}

console.log('motion settings checks passed');
