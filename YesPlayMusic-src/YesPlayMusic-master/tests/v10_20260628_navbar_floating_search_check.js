const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(
  path.join(root, 'src', 'components', 'Navbar.vue'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

for (const text of [
  'class="search-field"',
  ':class="{ active: inputFocus }"',
  'class="input"',
  '@submit.prevent="doSearch"',
  'v-model="keywords"',
  '@keydown.enter.prevent="doSearch"',
  ':aria-label="$t(\'nav.search\')"',
  ':placeholder="$t(\'nav.search\')"',
  'border: 2px solid transparent;',
  'background-color: rgba(18, 20, 24, 0.86);',
  'border: 2px solid #4a9dec;',
  'box-shadow: 0 0 0 7px rgba(74, 157, 236, 0.2);',
]) {
  assert(source.includes(text), `navbar dark glow search missing: ${text}`);
}

assert(
  !source.includes(':has('),
  'search styling must not depend on CSS :has because Electron 13 is too old'
);

assert(
  !source.includes('class="form-field"'),
  'dark glow search should not keep the previous floating label wrapper'
);

assert(
  !source.includes("<span>{{ $t('nav.search') }}</span>"),
  'dark glow search should not keep the previous floating label'
);

console.log('Navbar dark glow search contract check passed.');
