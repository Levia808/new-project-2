const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

const globalOffRule = html.match(/body\[data-motion="off"\] \.mode-page,[\s\S]*?\{\s*animation: none !important;/);
if (!globalOffRule) {
  fail('global motion-off animation rule was not found');
}

if (/settings-switch-(track|thumb)/.test(globalOffRule[0])) {
  fail('motion-off must not disable the switch-only animation');
}

const setMotionPreference = html.match(/function setMotionPreference\(key, enabled\) \{[\s\S]*?\n            \}/);
if (!setMotionPreference) {
  fail('setMotionPreference function was not found');
}

[
  'is-motion-toggle-updating',
  "shell.classList.add('is-motion-toggle-updating');",
  "shell.classList.remove('is-mode-switching', 'is-result-switching');",
  'window.clearTimeout(motionTimer);',
  'applyMotionPreferences();',
  'syncMotionControls();',
  'saveMotionPreferences();',
].forEach((needle) => {
  if (!setMotionPreference[0].includes(needle)) {
    fail(`setMotionPreference is missing scoped toggle behavior: ${needle}`);
  }
});

if (!html.includes('.music-shell.is-motion-toggle-updating .settings-grid')) {
  fail('settings page animation must be suppressed while a motion toggle is updating');
}

[
  '.music-shell.is-motion-toggle-updating .home-card',
  '.music-shell.is-motion-toggle-updating .track-row',
  '.music-shell.is-motion-toggle-updating .collection-card',
  'body[data-motion-content="on"] .music-shell.is-result-switching .home-card',
  'body[data-motion-content="on"] .music-shell.is-result-switching .track-row',
  'body[data-motion-content="on"] .music-shell.is-result-switching .collection-card',
].forEach((needle) => {
  if (!html.includes(needle)) {
    fail(`content motion must be scoped to real content switching: ${needle}`);
  }
});

[
  'body[data-motion-content="on"] .home-card',
  'body[data-motion-content="on"] .track-row',
  'body[data-motion-content="on"] .collection-card',
].forEach((needle) => {
  if (html.includes(needle)) {
    fail(`content motion must not be globally active while toggles change: ${needle}`);
  }
});

console.log('motion toggle scope checks passed');
