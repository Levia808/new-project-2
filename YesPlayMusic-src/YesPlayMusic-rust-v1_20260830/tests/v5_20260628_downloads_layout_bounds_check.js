const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const file = path.join(root, 'src', 'views', 'downloads.vue');
const source = fs.readFileSync(file, 'utf8');
const style = source.match(/<style[\s\S]*?>([\s\S]*?)<\/style>/)?.[1] || '';

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  !/width:\s*(?:min\([^;]*100vw|calc\([^;]*100vw|100vw)/.test(style),
  'downloads view must not size containers from viewport width inside the app content area'
);
assert(
  /\.downloads-page\s*{[\s\S]*?max-width:\s*100%/.test(style) &&
    /\.downloads-page\s*{[\s\S]*?overflow-x:\s*hidden/.test(style),
  'downloads page must constrain horizontal overflow'
);
assert(
  /\.downloads-shell\s*{[\s\S]*?width:\s*min\(1180px,\s*100%\)/.test(style) &&
    /\.downloads-shell\s*{[\s\S]*?padding:\s*4px clamp/.test(style),
  'downloads shell must size against its parent and keep inner breathing room'
);
assert(
  /\.history-tools\s*{[\s\S]*?flex-wrap:\s*wrap/.test(style),
  'download filters must wrap instead of overflowing the right edge'
);
assert(
  /grid-template-columns:\s*minmax\(0,\s*1fr\)\s*minmax\(0,\s*max-content\)/.test(
    style
  ),
  'download hero must allow the title column to shrink before overflowing'
);

console.log('Downloads layout bounds check passed.');
