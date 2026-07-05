const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const mainPy = fs.readFileSync(path.join(root, 'main.py'), 'utf8');
const adapter = fs.readFileSync(path.join(root, 'tools', 'yesplaymusic-adapter', 'v1_20260627_netease_url_client.js'), 'utf8');
const plan = fs.readFileSync(path.join(root, 'docs', 'v60_20260627_yesplaymusic_integration_plan.md'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

[
  "@app.route('/song/url', methods=['GET', 'POST'])",
  "@app.route('/api/song/url', methods=['GET', 'POST'])",
  "@app.route('/song/url/v1', methods=['GET', 'POST'])",
  "@app.route('/api/song/url/v1', methods=['GET', 'POST'])",
  "@app.route('/download', methods=['GET', 'POST'])",
  "@app.route('/api/download-task', methods=['POST'])",
  "@app.route('/api/download-history', methods=['GET'])",
  "@app.route('/api/member-cookie', methods=['GET', 'POST'])",
].forEach((text) => {
  if (!mainPy.includes(text)) {
    fail(`main.py missing YesPlayMusic-compatible route: ${text}`);
  }
});

[
  "export async function resolveSongUrl(id, level = 'lossless')",
  "export async function createDownloadTask(id, quality = 'lossless')",
  "export async function downloadSongToFile(id, quality = 'lossless')",
  "export async function saveMemberCookie(cookie, options = {})",
  "localStorage.getItem('neteaseUrlServiceBaseUrl')",
].forEach((text) => {
  if (!adapter.includes(text)) {
    fail(`adapter missing expected API: ${text}`);
  }
});

[
  'P1：播放解析接管',
  'P2：下载功能',
  'P3：Cookie 与会员音质',
  'P4：桌面端服务启动',
].forEach((text) => {
  if (!plan.includes(text)) {
    fail(`integration plan missing phase: ${text}`);
  }
});

console.log('yesplaymusic adapter checks passed');
