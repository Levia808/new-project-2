const fs = require('fs');
const path = require('path');

const MAX_UNPACKED_BYTES = 380 * 1024 * 1024;
const MAX_UNPACKED_FILES = 4500;
const MIN_QR_POLL_INTERVAL_MS = 3000;

function fail(message) {
    throw new Error(message);
}

function walkFiles(dir) {
    const stack = [dir];
    const files = [];
    while (stack.length) {
        const current = stack.pop();
        for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
            const fullPath = path.join(current, entry.name);
            if (entry.isDirectory()) {
                stack.push(fullPath);
            } else if (entry.isFile()) {
                files.push(fullPath);
            }
        }
    }
    return files;
}

const pkg = JSON.parse(fs.readFileSync('package.json', 'utf8'));
const mainJs = fs.readFileSync(path.join('electron', 'main.js'), 'utf8');
const mainPy = fs.readFileSync('main.py', 'utf8');
const html = fs.readFileSync(path.join('templates', 'index.html'), 'utf8');
const acceptanceScript = fs.readFileSync(path.join('tools', 'v1_20260622_acceptance_check.py'), 'utf8');

if (!pkg.scripts || !pkg.scripts['check:acceptance']) {
    fail('package.json must expose check:acceptance for release verification');
}

if (pkg.scripts['check:docs'] !== 'node tests/v1_20260622_docs_check.js') {
    fail('package.json should expose npm run check:docs');
}

if (!pkg.scripts['check:acceptance'].includes('tools\\v1_20260622_acceptance_check.py')) {
    fail('check:acceptance must run the versioned acceptance script');
}

if (!pkg.scripts['login:browser-cookie'] || !pkg.scripts['login:browser-cookie'].includes('--browser-login') || !pkg.scripts['login:browser-cookie'].includes('--verify-account')) {
    fail('package.json must expose browser Cookie login with account verification');
}

if (!pkg.scripts['login:browser-cookie:verify'] ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--browser-login') ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--verify-account') ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--verify-parse') ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--download') ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--level lossless') ||
    !pkg.scripts['login:browser-cookie:verify'].includes('--fallback-song-ids')) {
    fail('package.json must expose strict browser Cookie login plus high-quality parse/download verification');
}

if (!pkg.scripts['login:verify-current'] ||
    !pkg.scripts['login:verify-current'].includes('tools\\parse_self_check.py') ||
    !pkg.scripts['login:verify-current'].includes('--probe-account') ||
    !pkg.scripts['login:verify-current'].includes('--level lossless') ||
    !pkg.scripts['login:verify-current'].includes('--fallback-song-ids') ||
    !pkg.scripts['login:verify-current'].includes('--download')) {
    fail('package.json must expose current Cookie login plus high-quality parse/download verification');
}

if (pkg.scripts['check:ui'] !== 'node tests/v1_20260622_ui_quality_check.js') {
    fail('package.json should expose npm run check:ui');
}

if (!pkg.scripts['check:performance'] || !pkg.scripts['check:performance'].includes('tests/v2_20260622_runtime_performance_check.js')) {
    fail('package.json check:performance should include the runtime performance smoke test');
}

if (!acceptanceScript.includes('"login_proven": login_proven') || !/"complete":\s*all_checks_passed\s*and\s*login_proven/.test(acceptanceScript)) {
    fail('Acceptance script must not mark completion without real login proof');
}
if (!acceptanceScript.includes('"high_quality_proven": high_quality_proven') || !/"complete":\s*all_checks_passed[\s\S]*and\s*high_quality_proven/.test(acceptanceScript)) {
    fail('Acceptance script must not mark completion without member high-quality parse proof');
}
if (!acceptanceScript.includes('parser.add_argument("--level", default="lossless"')) {
    fail('Acceptance script should default final verification to lossless quality');
}
if (!acceptanceScript.includes('"ui_quality"') || !acceptanceScript.includes('"npm.cmd", "run", "check:ui"')) {
    fail('Acceptance script should include the UI quality gate');
}
if (!acceptanceScript.includes('"documentation"') || !acceptanceScript.includes('"npm.cmd", "run", "check:docs"')) {
    fail('Acceptance script should include the documentation gate');
}
if (!acceptanceScript.includes('"ui_quality_proven": ui_quality_proven') || !/"complete":\s*all_checks_passed[\s\S]*and\s*ui_quality_proven/.test(acceptanceScript)) {
    fail('Acceptance summary should require UI quality proof');
}
if (!acceptanceScript.includes('"documentation_proven": documentation_proven') || !/"complete":\s*all_checks_passed[\s\S]*and\s*documentation_proven/.test(acceptanceScript)) {
    fail('Acceptance summary should require documentation proof');
}
if (!acceptanceScript.includes('"player_proven": player_proven') || !acceptanceScript.includes('"packaging_proven": packaging_proven')) {
    fail('Acceptance script must expose player and packaging proof in its summary');
}

if (!mainJs.includes("LOG_LEVEL: process.env.LOG_LEVEL || 'WARNING'")) {
    fail('Packaged Electron runtime should default backend LOG_LEVEL to WARNING');
}

if (!mainJs.includes('LOG_MAX_BYTES') || !mainJs.includes('LOG_BACKUP_COUNT')) {
    fail('Packaged Electron runtime should set bounded backend log rotation');
}

if (!mainPy.includes('RotatingFileHandler') || !mainPy.includes('log_max_bytes') || !mainPy.includes('log_backup_count')) {
    fail('Backend logger must use bounded log rotation');
}

if (!mainJs.includes('String(2 * 1024 * 1024)') || !mainJs.includes("LOG_BACKUP_COUNT: process.env.LOG_BACKUP_COUNT || '3'")) {
    fail('Packaged backend log budget should default to 2MB with 3 backups');
}

if (!mainJs.includes('backgroundThrottling: true')) {
    fail('Electron renderer should keep background throttling enabled');
}

if (!mainJs.includes('function getBackendStdio()') || !mainJs.includes("['ignore', 'ignore', 'ignore']")) {
    fail('Packaged Electron backend stdio should be ignored to reduce background IO');
}

if (!mainJs.includes('stdio: getBackendStdio()')) {
    fail('Electron backend spawn should use packaged stdio policy');
}

if (!mainJs.includes('app.requestSingleInstanceLock()') || !mainJs.includes("app.on('second-instance'")) {
    fail('Electron should prevent multiple desktop instances from spawning duplicate backends');
}

if (mainJs.includes('nodeIntegration: true')) {
    fail('Electron renderer must not enable Node integration');
}

if (!html.includes('setInterval(pollQrStatus, 3000)')) {
    fail(`QR polling interval must be at least ${MIN_QR_POLL_INTERVAL_MS} ms`);
}

if (!html.includes('<audio preload="metadata"')) {
    fail('Local player should preload metadata only, not full audio');
}

if (/<audio[^>]+autoplay/i.test(html)) {
    fail('Local player must not autoplay audio');
}

for (const remoteAsset of ['src="http://', 'src="https://', 'href="http://', 'href="https://']) {
    if (html.includes(remoteAsset)) {
        fail(`Frontend should not load remote static assets: ${remoteAsset}`);
    }
}

const packageFiles = pkg.build && pkg.build.files ? pkg.build.files : [];
for (const forbidden of ['downloads/**/*', 'runtime/**/*', 'logs/**/*']) {
    if (packageFiles.includes(forbidden)) {
        fail(`Electron package must not include generated runtime data: ${forbidden}`);
    }
}

const extraResources = pkg.build && pkg.build.extraResources ? pkg.build.extraResources : [];
const venvResource = extraResources.find((item) => item.from === '.venv');
if (!venvResource) {
    fail('Electron package must include a Python virtual environment resource');
}
const venvFilters = venvResource.filter || [];
for (const requiredFilter of [
    '!**/__pycache__/**',
    '!**/*.pyc',
    '!Lib/site-packages/pip/**',
    '!Lib/site-packages/setuptools/**',
    '!Lib/site-packages/pkg_resources/**',
    '!**/tests/**',
    '!**/docs/**',
    '!**/examples/**',
]) {
    if (!venvFilters.includes(requiredFilter)) {
        fail(`Packaged Python runtime is missing size filter: ${requiredFilter}`);
    }
}

const unpackedDir = path.join('dist', 'win-unpacked');
if (fs.existsSync(unpackedDir)) {
    const files = walkFiles(unpackedDir);
    const totalBytes = files.reduce((sum, file) => sum + fs.statSync(file).size, 0);
    if (files.length > MAX_UNPACKED_FILES) {
        fail(`Unpacked app has too many files: ${files.length} > ${MAX_UNPACKED_FILES}`);
    }
    if (totalBytes > MAX_UNPACKED_BYTES) {
        fail(`Unpacked app is too large: ${totalBytes} > ${MAX_UNPACKED_BYTES}`);
    }
}

console.log('performance budget checks passed');
