const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

const settingsStart = html.indexOf('<div id="settings-area"');
const settingsEnd = html.indexOf('<div id="playlist-area"', settingsStart);
if (settingsStart < 0 || settingsEnd < 0) {
  fail('settings area was not found');
}

const settingsHtml = html.slice(settingsStart, settingsEnd);
[
  '<h3 class="settings-title">设置</h3>',
  'data-settings-view="menu"',
  'data-settings-view-target="save-account"',
  'data-settings-view-target="account"',
  'data-settings-view-target="motion"',
  'data-settings-view="save-account"',
  'data-settings-view="account"',
  'data-settings-view="motion"',
  '保存与账号参数',
  '我的账号',
  '动效',
  'id="settings-account-ready-state"',
  'id="settings-account-cookie-state"',
  'id="settings-member-verify-status"',
  'data-settings-target="download"',
  'data-settings-target="member"',
  'data-motion-pref="enabled"',
  'data-motion-pref="page"',
  'data-motion-pref="content"',
  'data-motion-pref="player"',
  'data-motion-pref="artwork"',
].forEach((needle) => {
  if (!settingsHtml.includes(needle)) {
    fail(`settings submenu marker is missing: ${needle}`);
  }
});

[
  '.settings-title {',
  '.settings-view {',
  '.settings-view.active {',
  '.settings-menu-card {',
  'function showSettingsView(view)',
  'document.querySelectorAll',
  "showSettingsView(settingsView);",
  "$(document).on('click', '[data-settings-view-target]'",
].forEach((needle) => {
  if (!html.includes(needle)) {
    fail(`settings submenu behavior is missing: ${needle}`);
  }
});

if (settingsHtml.includes('mode-banner')) {
  fail('settings page should not render the outer mode banner');
}

if (/data-mode="account"/.test(html) || /<option value="account">/.test(html)) {
  fail('account should be merged into settings instead of appearing as a top-level navigation mode');
}

if (html.includes('id="account-area"')) {
  fail('account area should be merged into the settings submenu instead of staying as a separate page');
}

const menuIndex = settingsHtml.indexOf('data-settings-view="menu"');
const saveIndex = settingsHtml.indexOf('data-settings-view="save-account"');
const accountIndex = settingsHtml.indexOf('data-settings-view="account"');
const motionIndex = settingsHtml.indexOf('data-settings-view="motion"');
const motionControlIndex = settingsHtml.indexOf('data-motion-pref="enabled"');
if (!(menuIndex >= 0 && saveIndex > menuIndex && accountIndex > saveIndex && motionIndex > accountIndex && motionControlIndex > motionIndex)) {
  fail('settings submenu order should be menu, save/account detail, account detail, then motion detail controls');
}

const showSettingsStart = html.indexOf('function showSettingsView(view)');
const showSettingsEnd = html.indexOf('function setMode(mode)', showSettingsStart);
if (showSettingsStart < 0 || showSettingsEnd < 0) {
  fail('showSettingsView implementation was not found');
}
const showSettingsBody = html.slice(showSettingsStart, showSettingsEnd);
if (showSettingsBody.includes('.filter(')) {
  fail('showSettingsView must not use MiniQuery.filter because the local helper does not implement it');
}

const setModeStart = html.indexOf('function setMode(mode)');
const setModeEnd = html.indexOf('function extractLinks', setModeStart);
if (setModeStart < 0 || setModeEnd < 0) {
  fail('setMode implementation was not found');
}
const setModeBody = html.slice(setModeStart, setModeEnd);
[
  "const settingsView = mode === 'account' ? 'account' : 'menu';",
  "if (mode === 'account') {",
  "mode = 'settings';",
  "if (mode === 'settings') {",
  "$.get('/api/member-cookie'",
].forEach((needle) => {
  if (!setModeBody.includes(needle)) {
    fail(`setMode account merge behavior is missing: ${needle}`);
  }
});

console.log('settings submenu checks passed');
