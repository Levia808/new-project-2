const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');
const mainPy = fs.readFileSync(path.join(root, 'main.py'), 'utf8');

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
  'let pendingHomeSongContext = null;',
  'function applyPendingHomeSongContext(songData)',
  "picUrl: $(this).find('.home-cover img').first().attr('src') || ''",
  'data.data = applyPendingHomeSongContext(data.data);',
  'const coverUrl = syncPlayerArtwork(songData);',
  "$('#fullscreen-cover').attr('src', fullscreenCoverUrl).show();",
  'updateFullscreenPlayer(songData);',
].forEach((text) => requireText('recommend song cover playback chain', html, text));

requirePattern(
  'recommend song card renders the item cover',
  html,
  /function renderRecommendSongCard\(item, index\)[\s\S]*<div class="recommend-song-cover">\$\{renderHomeCover\(item \|\| \{\}\)\}<\/div>/
);

requirePattern(
  'home song click stores cover context before parsing',
  html,
  /if \(type === 'song' && id && \/\^\\d\+\$\/\.test\(String\(id\)\)\) \{[\s\S]*pendingHomeSongContext = \{[\s\S]*picUrl: \$\(this\)\.find\('\.home-cover img'\)\.first\(\)\.attr\('src'\) \|\| ''[\s\S]*\$\('#parse-btn'\)\.trigger\('click'\);/
);

requirePattern(
  'pending home song context feeds every player artwork alias',
  html,
  /if \(cover && !\(songData\.pic \|\| songData\.picUrl \|\| songData\.coverImgUrl \|\| songData\.pic_url\)\) \{[\s\S]*songData\.pic = cover;[\s\S]*songData\.picUrl = cover;[\s\S]*songData\.coverImgUrl = cover;[\s\S]*songData\.pic_url = cover;/
);

requirePattern(
  'toplist song cover uses shared NetEase cover resolver before chart cover',
  mainPy,
  /song_cover = \([\s\S]*_song_cover_url\(track\)[\s\S]*toplist\.get\('coverImgUrl'\)[\s\S]*toplist\.get\('picUrl'\)/
);

console.log('recommend song player cover checks passed');
