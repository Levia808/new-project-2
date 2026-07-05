const fs = require('fs');
const path = require('path');

const yesPlayMusicRoot = path.resolve(__dirname, '..');
const workspaceRoot = path.resolve(yesPlayMusicRoot, '..', '..');
const backendMain = path.join(workspaceRoot, 'Netease_url-main', 'main.py');
const preparedBackendMain = path.join(
  yesPlayMusicRoot,
  'build',
  'netease-url-backend',
  'Netease_url-main',
  'main.py'
);
const sources = [
  ['source backend', fs.readFileSync(backendMain, 'utf8')],
  ['prepared backend', fs.readFileSync(preparedBackendMain, 'utf8')],
];

function assertContains(text, label) {
  for (const [name, source] of sources) {
    if (!source.includes(text)) {
      throw new Error(`${label} missing in ${name} main.py: ${text}`);
    }
  }
}

for (const [route, label] of [
  ["@app.route('/user/account'", 'account profile route'],
  ["@app.route('/api/user/account'", 'account profile api alias'],
  ["@app.route('/likelist'", 'liked songs route'],
  ["@app.route('/api/likelist'", 'liked songs api alias'],
  ["@app.route('/user/record'", 'play history route'],
  ["@app.route('/api/user/record'", 'play history api alias'],
  ["@app.route('/album/sublist'", 'liked albums route'],
  ["@app.route('/artist/sublist'", 'liked artists route'],
  ["@app.route('/mv/sublist'", 'liked mvs route'],
]) {
  assertContains(route, label);
}

for (const [text, label] of [
  ['def nextmusic_user_account_api():', 'account profile handler'],
  ['def nextmusic_likelist_api():', 'liked songs handler'],
  ['def nextmusic_user_record_api():', 'play history handler'],
  ['def nextmusic_album_sublist_api():', 'liked albums handler'],
  ['def nextmusic_artist_sublist_api():', 'liked artists handler'],
  ['def nextmusic_mv_sublist_api():', 'liked mvs handler'],
  ['def proxy(self, path:', 'enhanced API proxy helper'],
  ['def user_record(self, uid:', 'enhanced user record helper'],
  ['def likelist(self, uid:', 'enhanced likelist helper'],
]) {
  assertContains(text, label);
}

console.log('Netease URL backend compatibility contract check passed.');
