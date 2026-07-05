const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');

function fail(message) {
  console.error(message);
  process.exit(1);
}

[
  'done: function(callback) { successCallbacks.push(callback); return this; }',
  'fail: function(callback) { failCallbacks.push(callback); return this; }',
  'always: function(callback) { alwaysCallbacks.push(callback); return this; }',
  'let didTimeout = false;',
  'didTimeout = true;',
  "timeout: 8000",
  '}, 700);',
].forEach((needle) => {
  if (!html.includes(needle)) {
    fail(`missing ajax/repeat-loading behavior: ${needle}`);
  }
});

const renderEvents = [];
const timerQueue = [];
let networkCalls = 0;
let homeFeedLoaded = false;
let homeFeedPayload = null;
let homeFeedRenderTimer = null;
let homeFeedRequest = null;
let homeFeedRequestSerial = 0;

const windowLike = {
  setTimeout(callback, delay) {
    const timer = { callback, delay, cleared: false };
    timerQueue.push(timer);
    return timer;
  },
  clearTimeout(timer) {
    if (timer) timer.cleared = true;
  },
};

function renderHomeFeed(payload) {
  renderEvents.push(payload && payload.__loading ? 'loading' : payload && payload.sections ? 'content' : 'other');
}

function fakeAjax() {
  networkCalls += 1;
  let doneCallback = null;
  let alwaysCallback = null;
  const request = {
    readyState: 1,
    abort() {
      request.readyState = 4;
    },
    done(callback) {
      doneCallback = callback;
      return request;
    },
    fail() {
      return request;
    },
    always(callback) {
      alwaysCallback = callback;
      return request;
    },
    resolve(payload) {
      request.readyState = 4;
      if (doneCallback) doneCallback(payload);
      if (alwaysCallback) alwaysCallback(request);
    },
  };
  homeFeedRequest = request;
  return request;
}

function loadHomeFeed(force) {
  if (homeFeedRenderTimer) {
    windowLike.clearTimeout(homeFeedRenderTimer);
    homeFeedRenderTimer = null;
  }
  if (force && homeFeedRequest && homeFeedRequest.readyState !== 4) {
    homeFeedRequestSerial += 1;
    homeFeedRequest.abort();
    homeFeedRequest = null;
    homeFeedLoaded = false;
  }
  renderHomeFeed({ __loading: true });
  if (homeFeedLoaded && !force) {
    if (homeFeedPayload) {
      homeFeedRenderTimer = windowLike.setTimeout(function() {
        renderHomeFeed(homeFeedPayload);
        homeFeedRenderTimer = null;
      }, 700);
    }
    if (!homeFeedPayload && !homeFeedRequest) {
      homeFeedLoaded = false;
    } else {
      return;
    }
  }
  const requestSerial = homeFeedRequestSerial + 1;
  homeFeedRequestSerial = requestSerial;
  homeFeedLoaded = true;
  homeFeedRequest = fakeAjax()
    .done(function(response) {
      if (requestSerial !== homeFeedRequestSerial) {
        return;
      }
      const payload = response && response.data ? response.data : response;
      homeFeedPayload = payload || {};
      renderHomeFeed(homeFeedPayload);
    })
    .always(function() {
      if (requestSerial === homeFeedRequestSerial) {
        homeFeedRequest = null;
      }
    });
}

loadHomeFeed(false);
if (renderEvents.join(',') !== 'loading') {
  fail(`first open should render loading first, got ${renderEvents.join(',')}`);
}
homeFeedRequest.resolve({ data: { sections: [{ id: 'recommend', items: [1] }] } });
if (renderEvents.join(',') !== 'loading,content') {
  fail(`first response should render content, got ${renderEvents.join(',')}`);
}

loadHomeFeed(false);
if (renderEvents.join(',') !== 'loading,content,loading') {
  fail(`second open should render loading before cached content, got ${renderEvents.join(',')}`);
}
if (networkCalls !== 1) {
  fail(`second open should use cached payload without another network call, got ${networkCalls}`);
}
const restoreTimer = timerQueue[timerQueue.length - 1];
if (!restoreTimer || restoreTimer.delay !== 700) {
  fail(`cached restore should use a 700ms visible loading window, got ${restoreTimer && restoreTimer.delay}`);
}
restoreTimer.callback();
if (renderEvents.join(',') !== 'loading,content,loading,content') {
  fail(`second open should restore cached content after loading, got ${renderEvents.join(',')}`);
}

console.log('homefeed repeat animation behavior passed');
