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
  navbar.includes('<el-segmented') &&
    navbar.includes(':options="navSegmentOptions"') &&
    navbar.includes('aria-label="主导航"'),
  'navbar must use the accessible segmented navigation control'
);
assert(
  navbar.includes('navSegmentOptions() {') &&
    navbar.includes('value: to, label'),
  'navigation options must preserve each section route as its value'
);
assert(
  navbar.includes('activeNavValue() {') &&
    navbar.includes('item.routeNames.includes(this.$route.name)'),
  'the selected segment must follow the current route and nested route names'
);
assert(
  navbar.includes('@change="navigateToSection"') &&
    navbar.includes('navigateToSection(path)') &&
    navbar.includes('this.$router.push(path)'),
  'selecting a segment must navigate through the existing Vue Router'
);
assert(
  navbar.includes("label: '下载'") && navbar.includes("to: '/downloads'"),
  'downloads entry must keep the migrated download route with readable text'
);
assert(
  navbar.includes('this.$router.go(-1)') &&
    navbar.includes('this.$router.go(1)'),
  'the previous and next history controls must remain unchanged'
);

console.log('Navbar segmented navigation contract check passed.');
