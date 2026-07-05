const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

if (!/\.control-area\.active\s*\{[\s\S]*?animation:\s*contentIn 0\.22s ease both;[\s\S]*?\}/.test(html)) {
  fail('base control-area enter animation was not found');
}

if (!/body\[data-motion-page="on"\] \.control-area\.active\s*\{[\s\S]*?animation:\s*none;[\s\S]*?\}/.test(html)) {
  fail('base contentIn animation must be disabled when page motion owns navigation enter motion');
}

if (!/\.control-area\.active\.mode-page\s*\{[\s\S]*?animation:\s*none;[\s\S]*?\}/.test(html)) {
  fail('mode-page parent animation must be disabled to avoid double enter motion');
}

if (!/body\[data-motion-page="on"\] \.music-shell\.is-mode-switching \.control-area\.active\.mode-page\s*\{[\s\S]*?animation:\s*none;[\s\S]*?\}/.test(html)) {
  fail('mode-page parent animation must override the page-level enter animation');
}

[
  'id="library-area" class="mode-page control-area focus-page"',
  'id="playlist-area" class="mode-page control-area focus-page"',
  'id="album-area" class="mode-page control-area focus-page"',
  'body[data-motion-page="on"] .music-shell.is-mode-switching .mode-grid',
  'body[data-motion-page="on"] .music-shell.is-mode-switching .settings-grid',
].forEach((needle) => {
  if (!html.includes(needle)) {
    fail(`missing expected my subnav motion marker: ${needle}`);
  }
});

[
  'body[data-motion-page="on"] .music-shell.is-mode-switching .mode-banner',
  'body[data-motion-page="on"] .music-shell.is-mode-switching .mode-stack',
].forEach((needle) => {
  if (html.includes(needle)) {
    fail(`nested mode-page elements must not each run page enter motion: ${needle}`);
  }
});

console.log('my subnav motion checks passed');
