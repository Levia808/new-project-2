const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

[
  '.transport {',
  '.transport button',
  '.hero-quick-row',
].forEach((deadSelector) => {
  if (html.includes(deadSelector)) {
    fail(`dead UI selector should stay removed: ${deadSelector}`);
  }
});

[
  '.fullscreen-transport',
  'function playerIcon(name)',
  'id="player-fullscreen"',
  'class="global-search"',
].forEach((liveSelector) => {
  if (!html.includes(liveSelector)) {
    fail(`live UI path was accidentally removed: ${liveSelector}`);
  }
});

console.log('dead component cleanup checks passed');
