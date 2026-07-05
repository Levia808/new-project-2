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
  'id="follow-result"',
  'id="home-follow-page"',
  "const homeModes = new Set(['home', 'featured', 'follow']);",
  "follow: 'follow-result'",
  "follow: '#follow-result'",
  "$('#recommend-result, #featured-result, #follow-result').addClass('d-none').removeClass('active');",
].forEach((text) => requireText('follow home mount chain', text));

requirePattern(
  'non-home active result cleanup includes follow',
  /else if \(\$\('#recommend-result'\)\.hasClass\('active'\) \|\|[\s\S]*\$\('#featured-result'\)\.hasClass\('active'\) \|\|[\s\S]*\$\('#follow-result'\)\.hasClass\('active'\)\) \{[\s\S]*\$\('#recommend-result, #featured-result, #follow-result'\)/
);

console.log('home follow mount checks passed');
