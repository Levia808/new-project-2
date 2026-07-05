const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const file = path.join(root, 'src', 'views', 'downloads.vue');
const source = fs.readFileSync(file, 'utf8');

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function section(name) {
  const match = source.match(
    new RegExp(`<${name}(?:\\s[^>]*)?>[\\s\\S]*?<\\/${name}>`)
  );
  assert(match, `downloads.vue missing <${name}> section`);
  return match[0];
}

const template = section('template');
const script = section('script');
const style = section('style');

assert(
  template.includes('class="download-hero"') &&
    template.includes('下载历史') &&
    template.includes('class="summary-grid"'),
  'downloads view must match the history-first design'
);
assert(
  template.includes('v-for="task in filteredHistory"'),
  'downloads view must render backend download history rows'
);
assert(
  template.includes('primaryAction(task).enabled') &&
    template.includes('@click="controlDownloadTask(task)"'),
  'downloads view must expose only one backend-driven row action'
);
assert(
  template.includes('downloadHistoryError'),
  'downloads view must render history failure state'
);
assert(
  !template.includes('Cookie') &&
    !template.includes('扫码登录') &&
    !template.includes('解析播放') &&
    !template.includes('下载当前音质'),
  'downloads view must not reintroduce login, parse, or direct download controls'
);

const computedIndex = script.indexOf('computed:');
const methodsIndex = script.indexOf('methods:');
assert(computedIndex > -1, 'downloads view missing computed block');
assert(methodsIndex > -1, 'downloads view missing methods block');
assert(
  computedIndex < methodsIndex,
  'computed block must not be nested inside methods'
);
assert(
  (script.match(/methods:/g) || []).length === 1,
  'downloads view must have one methods block'
);
assert(
  script.includes('getDownloadHistory'),
  'downloads view must read backend history'
);
assert(
  script.includes('pauseDownloadTask'),
  'downloads view must call backend pause'
);
assert(
  script.includes('resumeDownloadTask'),
  'downloads view must call backend resume'
);
assert(
  script.includes('retryDownloadTask'),
  'downloads view must call backend retry'
);
assert(
  script.includes('showDownloadTaskFile'),
  'downloads view must open completed files through backend'
);
assert(
  script.includes('primaryAction(task)'),
  'downloads view must derive actions from primary_action'
);
assert(
  script.includes("action: 'wait'") && script.includes('enabled: false'),
  'queued and metadata states must render disabled wait actions'
);
assert(
  script.includes('this.downloadHistoryError = `下载历史获取失败：'),
  'downloads view must keep download history failures visible'
);

assert(
  style.includes('.history-row'),
  'downloads view missing history row styles'
);
assert(
  style.includes('.history-action'),
  'downloads view missing single action button styles'
);
assert(
  style.includes('&:disabled'),
  'downloads view missing disabled button styling'
);
assert(
  style.includes('.progress-line'),
  'downloads view missing live progress styling'
);

console.log('Downloads view contract check passed.');
