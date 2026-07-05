const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

[
  'data-mode="follow"',
  '<option value="follow">',
  'id="follow-area"',
  'id="follow-result"',
  'id="home-follow-page"',
  "follow: 'follow-area'",
  "follow: '#follow-result'",
  "const homeModes = new Set(['home', 'featured', 'follow'])",
].forEach((text) => {
  if (html.includes(text)) {
    throw new Error(`Follow page entry point should be removed: ${text}`);
  }
});

[
  "const homeModes = new Set(['home', 'featured'])",
  'function renderRecommendPage(payload)',
  'function renderFeaturedPage(payload)',
  'function renderArtistPage(payload)',
  "url: '/api/artist/feed'",
].forEach((text) => {
  if (!html.includes(text)) {
    throw new Error(`Expected UI capability is missing after removing Follow page: ${text}`);
  }
});

console.log('remove follow page checks passed');
