const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

function requireText(label, text) {
  if (!html.includes(text)) {
    fail(`${label} is missing: ${text}`);
  }
}

function requirePattern(label, pattern) {
  if (!pattern.test(html)) {
    fail(`${label} is missing`);
  }
}

[
  'id="settings_member_cookie"',
  'id="settings-qr-login-btn"',
  'id="settings-browser-cookie-login-btn"',
  'id="settings-network-check-btn"',
  'id="settings-qr-auto-download-verify"',
  'id="settings_verify_song_id"',
  'id="settings_verify_level"',
  'id="settings-member-acceptance-btn"',
  'id="settings-candidate-scan-btn"',
  'id="settings-qr-state"',
  'id="settings-member-verify-state"',
].forEach((text) => requireText('settings account control', text));

[
  'function syncMemberFieldsFromSettings()',
  "$('#member_cookie').val($('#settings_member_cookie').val())",
  "$('#verify_song_id').val($('#settings_verify_song_id').val() || '33894312')",
  "$('#candidate_song_ids').val($('#settings_candidate_song_ids').val() || '')",
  "$('#qr-auto-download-verify').prop('checked', $('#settings-qr-auto-download-verify').prop('checked'))",
  "$(document).on('click', '#settings-cookie-login-btn'",
  "$(document).on('click', '#settings-qr-login-btn'",
  "$(document).on('click', '#settings-browser-cookie-login-btn'",
  "$(document).on('click', '#settings-network-check-btn'",
  "$(document).on('click', '#settings-member-acceptance-btn'",
  "$(document).on('click', '#settings-candidate-scan-btn'",
  "$('#settings-qr-state').text",
  "$('#settings-member-verify-state').text",
  "$('#settings-network-check-state').text",
].forEach((text) => requireText('settings account wiring', text));

requirePattern(
  'settings cookie login reads settings cookie before old member flow',
  /\$\(document\)\.on\('click', '#settings-cookie-login-btn'[\s\S]*syncMemberFieldsFromSettings\(\);[\s\S]*const cookie = \$\('#member_cookie'\)\.val\(\)\.trim\(\);[\s\S]*\$\('#cookie-login-btn'\)\.trigger\('click'\);/
);

requirePattern(
  'settings qr state mirrors qr image rendering',
  /function renderQrImage\(qrImage, qrUrl, qrImageUrl\)[\s\S]*#settings-qr-image[\s\S]*#settings-qr-placeholder[\s\S]*#settings-qr-state/
);

if (html.includes('<span class="textarea-box">MUSIC_U=...; __csrf=...; NMTID=...;</span>')) {
  fail('settings account cookie input must be a real textarea, not static text');
}

console.log('settings account login checks passed');
