const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const mainPy = fs.readFileSync(path.join(root, 'main.py'), 'utf8');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');
const electronMain = fs.readFileSync(path.join(root, 'electron', 'main.js'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

function requireText(label, source, text) {
  if (!source.includes(text)) {
    fail(`${label} is missing: ${text}`);
  }
}

function requirePattern(label, source, pattern) {
  if (!pattern.test(source)) {
    fail(`${label} is missing`);
  }
}

[
  "'login_required': not usable_for_member",
  "'reuse_until_cookie_invalid': usable_for_member",
  "'login_state': 'reusable' if usable_for_member else ('placeholder' if placeholder else 'missing')",
  "data.get('force_login') or data.get('force') or data.get('relogin')",
  "if not force_login and cookie_info.get('ready_for_parse'):",
  "'login_status': 'reused'",
  "'reuse_existing_cookie': True",
  "'expires_when': 'netease_cookie_invalid'",
].forEach((text) => requireText('backend cookie reuse contract', mainPy, text));

[
  'function markCookieLoginReused(memberInfo)',
  'function restoreMemberSessionOnStartup()',
  "stopQrPolling();",
  "renderMemberConfig(memberInfo || {});",
  "$.get('/api/member-cookie', function(data)",
  "renderAccountSummary(memberInfo);",
  "已自动复用本地网易云登录态，Cookie 失效前无需再次扫码",
  "已复用本地网易云登录态，Cookie 失效前无需再次扫码",
  "const forceLogin = String($(this).text() || '').includes('重新');",
  "contentType: 'application/json'",
  "data: JSON.stringify({ force_login: forceLogin })",
  "if (data.data && data.data.login_status === 'reused')",
  "markCookieLoginReused(data.data.member);",
  "后端未返回 qr_key",
].forEach((text) => requireText('frontend cookie reuse handling', html, text));

requirePattern(
  'frontend handles reused login before assigning qr key',
  html,
  /if \(data\.data && data\.data\.login_status === 'reused'\)[\s\S]*markCookieLoginReused\(data\.data\.member\);[\s\S]*return;[\s\S]*if \(!data\.data \|\| !data\.data\.qr_key\)[\s\S]*currentQrKey = data\.data\.qr_key;/
);

requirePattern(
  'startup restore runs after home mode initialization',
  html,
  /setMode\('home'\);\s*restoreMemberSessionOnStartup\(\);/
);

requirePattern(
  'startup restore refreshes home feed only when cookie is reusable',
  html,
  /function restoreMemberSessionOnStartup\(\)[\s\S]*const cookie = memberInfo\.cookie \|\| memberInfo;[\s\S]*if \(cookie && cookie\.ready_for_parse\)[\s\S]*refreshHomeFeedAfterAuthChange\(memberInfo\);/
);

requireText(
  'embedded Electron login forces a fresh QR',
  electronMain,
  "postJson(port, '/api/qr-login/create', { force_login: true })"
);

console.log('cookie reuse login checks passed');
