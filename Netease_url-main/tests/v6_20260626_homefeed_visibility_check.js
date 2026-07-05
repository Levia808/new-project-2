const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

const setModeStart = html.indexOf('function setMode(mode)');
const setModeEnd = html.indexOf('function extractLinks', setModeStart);
if (setModeStart < 0 || setModeEnd < 0) {
  fail('setMode function was not found');
}

const setMode = html.slice(setModeStart, setModeEnd);
const homeBranchMatch = setMode.match(/if \(homeModes\.has\(mode\)\) \{[\s\S]*?\} else if/);
if (!homeBranchMatch) {
  fail('home mode branch was not found');
}

const homeBranch = homeBranchMatch[0];
[
  "$('.results-panel').show();",
  "$('#empty-state').hide();",
  'renderHomePage(mode);',
  'loadHomeFeed(false);',
].forEach((text) => {
  if (!homeBranch.includes(text)) {
    fail(`home mode branch is missing: ${text}`);
  }
});

const showIndex = homeBranch.indexOf("$('.results-panel').show();");
const hideEmptyIndex = homeBranch.indexOf("$('#empty-state').hide();");
const renderIndex = homeBranch.indexOf('renderHomePage(mode);');
const loadIndex = homeBranch.indexOf('loadHomeFeed(false);');
if (!(showIndex >= 0 && hideEmptyIndex > showIndex && renderIndex > hideEmptyIndex && loadIndex > renderIndex)) {
  fail('home mode branch must restore the result panel before rendering/loading home content');
}

const focusHideIndex = setMode.indexOf("$('.results-panel').hide();");
if (focusHideIndex < 0) {
  fail('focus modes must still hide the result panel outside home');
}
if (focusHideIndex < loadIndex) {
  fail('result panel hide must not run before the home branch finishes');
}

[
  ['main leaves renderer events available', /\.main\s*\{[\s\S]*?-webkit-app-region:\s*no-drag;/],
  ['topbar leaves renderer events available', /\.topbar\s*\{[\s\S]*?-webkit-app-region:\s*no-drag;/],
  ['search remains interactive', /\.global-search\s*\{[\s\S]*?-webkit-app-region:\s*no-drag;/],
  ['drag strip uses ipc dragging without native resizing side effects', /\.window-drag-strip\s*\{[\s\S]*?width:\s*150px;[\s\S]*?z-index:\s*23;[\s\S]*?pointer-events:\s*auto;[\s\S]*?-webkit-app-region:\s*no-drag;/],
  ['search stays above drag strip', /\.topbar\s*\{[\s\S]*?z-index:\s*22;/],
].forEach(([label, pattern]) => {
  if (!pattern.test(html)) {
    fail(`${label} is missing`);
  }
});

[
  'function isInDragStrip(event)',
  "document.addEventListener('pointerdown', beginDrag, true);",
  "document.addEventListener('mousedown', beginDrag, true);",
].forEach((text) => {
  if (!html.includes(text)) {
    fail(`capture-phase drag behavior is missing: ${text}`);
  }
});

const electronMain = fs.readFileSync(path.join(root, 'electron', 'main.js'), 'utf8');
[
  'width: bounds.width',
  'height: bounds.height',
  'mainWindow.setBounds({',
  'width: activeWindowDrag.width',
  'height: activeWindowDrag.height',
].forEach((text) => {
  if (!electronMain.includes(text)) {
    fail(`drag movement must preserve window size: ${text}`);
  }
});
if (electronMain.includes('mainWindow.setPosition(nextX, nextY')) {
  fail('drag movement must not use setPosition without preserving current bounds');
}

const loadHomeFeedStart = html.indexOf('function loadHomeFeed(force)');
const loadHomeFeedEnd = html.indexOf('function replaceBrokenHomeImage', loadHomeFeedStart);
if (loadHomeFeedStart < 0 || loadHomeFeedEnd < 0) {
  fail('loadHomeFeed function was not found');
}
const loadHomeFeedBody = html.slice(loadHomeFeedStart, loadHomeFeedEnd);
const loadingIndex = loadHomeFeedBody.indexOf('renderHomeFeed({ __loading: true });');
const guardIndex = loadHomeFeedBody.indexOf('if (homeFeedLoaded && !force)');
const cachedRestoreIndex = loadHomeFeedBody.indexOf('renderHomeFeed(homeFeedPayload);');
[
  'let homeFeedPayload = null;',
  'let homeFeedRenderTimer = null;',
  'let homeFeedRequest = null;',
  'let homeFeedRequestSerial = 0;',
  'homeFeedPayload = payload || {};',
  "timeout: 8000",
  "首页数据请求超时，请确认本地服务仍在运行。",
  'done: function(callback) { successCallbacks.push(callback); return this; }',
  'AbortController',
].forEach((text) => {
  if (!html.includes(text)) {
    fail(`repeatable homefeed loading state is missing: ${text}`);
  }
});
if (!(loadingIndex >= 0 && guardIndex > loadingIndex && cachedRestoreIndex > guardIndex)) {
  fail('loadHomeFeed must show loading before cached early return and then restore cached payload');
}
if (!loadHomeFeedBody.includes('}, 700);')) {
  fail('cached homefeed restore should stay visible long enough for the loading animation to be perceived');
}

function createFakeJquery() {
  const nodes = new Map();
  const calls = [];
  function ensure(selector) {
    if (!nodes.has(selector)) {
      nodes.set(selector, {
        selector,
        display: '',
        classes: new Set(selector.includes('result') ? ['result-block'] : []),
      });
    }
    return nodes.get(selector);
  }
  function api(selector) {
    const node = ensure(selector);
    return {
      selector,
      show() {
        node.display = 'block';
        calls.push(`${selector}.show`);
        return this;
      },
      hide() {
        node.display = 'none';
        calls.push(`${selector}.hide`);
        return this;
      },
      addClass(names) {
        String(names).split(/\s+/).filter(Boolean).forEach((name) => node.classes.add(name));
        return this;
      },
      removeClass(names) {
        String(names).split(/\s+/).filter(Boolean).forEach((name) => node.classes.delete(name));
        return this;
      },
      toggleClass(name, enabled) {
        if (enabled) node.classes.add(name);
        else node.classes.delete(name);
        return this;
      },
      hasClass(name) {
        return node.classes.has(name);
      },
      val() {
        return this;
      },
      text() {
        return this;
      },
    };
  }
  api.nodes = nodes;
  api.calls = calls;
  return api;
}

{
  const $ = createFakeJquery();
  const homeModes = new Set(['home', 'featured']);
  function renderHomePage(mode) {
    const page = {
      home: '#recommend-result',
      featured: '#featured-result',
    }[mode] || '#recommend-result';
    $('#recommend-result, #featured-result').addClass('d-none').removeClass('active');
    $(page).removeClass('d-none').addClass('active');
  }
  let loaded = false;
  function loadHomeFeed() {
    loaded = true;
  }
  function setModeSim(mode) {
    $('.workspace-grid').toggleClass('home-active', homeModes.has(mode));
    $('.workspace-grid').toggleClass('focus-mode', !homeModes.has(mode));
    $('.results-panel').toggleClass('home-results', homeModes.has(mode));
    if (homeModes.has(mode)) {
      $('.results-panel').show();
      $('#empty-state').hide();
      renderHomePage(mode);
      loadHomeFeed(false);
    } else if ($('#recommend-result').hasClass('active') ||
      $('#featured-result').hasClass('active')) {
      $('#recommend-result, #featured-result')
        .addClass('d-none')
        .removeClass('active');
      $('#empty-state').show();
    }
    if (['library', 'playlist', 'album', 'download', 'account', 'settings', 'member'].includes(mode)) {
      $('.workspace-grid').addClass('focus-mode');
      $('.results-panel').hide();
    }
  }
  setModeSim('library');
  if ($.nodes.get('.results-panel').display !== 'none') {
    fail('library mode should hide results panel in the simulation');
  }
  setModeSim('featured');
  if ($.nodes.get('.results-panel').display !== 'block') {
    fail('featured mode did not restore the hidden results panel in the simulation');
  }
  if ($.nodes.get('#empty-state').display !== 'none') {
    fail('featured mode did not hide the empty state in the simulation');
  }
  if (!loaded) {
    fail('homefeed was not loaded in the simulation');
  }
}

[
  'beginWindowDrag',
  'moveWindowDrag',
  'endWindowDrag',
  'bindDesktopWindowDrag();',
  "dragStrip.addEventListener('mousedown', beginDrag);",
  "document.addEventListener('mousemove', moveDrag);",
  'function homeLoadingView(label)',
  'function homeErrorView(message)',
  'renderHomeFeed({ __loading: true });',
  "renderHomeFeed({ __error: '首页数据暂不可用，请稍后重试。' });",
  "$(document).on('click', '#home-retry-btn'",
].forEach((text) => {
  const dynamicHomeErrorCheck = text.includes('__error') && html.includes('renderHomeFeed({ __error: reason });');
  if (!html.includes(text) && !dynamicHomeErrorCheck) {
    fail(`homefeed loading/error behavior is missing: ${text}`);
  }
});

console.log('homefeed visibility and loading checks passed');
