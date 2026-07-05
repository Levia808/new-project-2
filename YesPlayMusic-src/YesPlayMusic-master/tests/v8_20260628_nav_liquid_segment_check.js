const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const navbar = fs.readFileSync(
  path.join(root, 'src', 'components', 'Navbar.vue'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  navbar.includes('v-for="(item, index) in navItems"') &&
    navbar.includes(':to="item.to"'),
  'navbar must keep route links data-driven instead of replacing navigation behavior'
);
assert(
  navbar.includes('<div class="liquid-slider" aria-hidden="true"></div>'),
  'navbar must render the liquid active slider'
);
assert(
  navbar.includes("display: inline-grid") &&
    navbar.includes('grid-template-columns: repeat(var(--nav-count)'),
  'navbar navigation must remain horizontally arranged'
);
assert(
  navbar.includes("label: '下载'") && navbar.includes("to: '/downloads'"),
  'downloads entry must keep the migrated download route with readable text'
);
assert(
  navbar.includes('--active-index') &&
    navbar.includes('transform: translateX(calc(var(--active-index) * 100%))'),
  'active route must drive horizontal liquid slider movement'
);

console.log('Navbar liquid segment check passed.');
