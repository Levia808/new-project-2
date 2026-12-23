const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const babel = require('@babel/core');
const compiler = require('vue-template-compiler');

const root = path.resolve(__dirname, '..');
let checks = 0;
const storage = { getItem: () => null, setItem() {}, removeItem() {} };
const progress = { start() {}, done() {} };
const quietConsole = { warn() {}, error() {} };

function load(file, imports = {}) {
  let source = fs.readFileSync(path.join(root, file), 'utf8');
  if (file.endsWith('.vue')) {
    const sfc = compiler.parseComponent(source);
    const template = compiler.compile(sfc.template.content);
    assert.deepStrictEqual(template.errors, [], `${file}: invalid template`);
    source = sfc.script.content;
  }
  const { code } = babel.transformSync(source, {
    babelrc: false,
    configFile: false,
    plugins: ['@babel/plugin-transform-modules-commonjs'],
  });
  const module = { exports: {} };
  vm.runInNewContext(
    code,
    {
      module,
      exports: module.exports,
      require(name) {
        if (name in imports) return imports[name];
        if (name.endsWith('.vue')) return {};
        throw new Error(`Unexpected import: ${name}`);
      },
      localStorage: storage,
      console: quietConsole,
      process: { env: {} },
      setTimeout,
      clearTimeout,
    },
    { filename: file }
  );
  return module.exports;
}

function view(file, api) {
  const options = load(file, {
    '@/api/others': api,
    '@/locale': { t: key => key },
    'change-case': {
      camelCase: text => text.replace(/-([a-z])/g, (_, c) => c.toUpperCase()),
    },
    nprogress: progress,
  }).default;
  const context = {
    ...options.data(),
    $options: options,
    $route: { name: 'search', query: { q: 'test' }, params: {} },
    $router: { push() {} },
    $refs: {},
    $nextTick: fn => fn(),
  };
  for (const [key, method] of Object.entries(options.methods)) {
    context[key] = method.bind(context);
  }
  for (const [key, getter] of Object.entries(options.computed)) {
    Object.defineProperty(context, key, { get: () => getter.call(context) });
  }
  return context;
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}

const tick = () => new Promise(resolve => setImmediate(resolve));

async function check(name, run) {
  await run();
  checks++;
  console.log(`PASS ${name}`);
}

async function main() {
  await check(
    'complete song search, playable mapping and explicit API errors',
    async () => {
      const requests = [];
      let response = {
        code: 200,
        result: { songs: [{ id: 1, al: { id: 2 }, ar: [{ id: 3 }] }] },
      };
      const api = load('src/api/others.js', {
        '@/utils/request': config => {
          requests.push(config);
          return Promise.resolve(response);
        },
        '@/utils/common': {
          mapTrackPlayableStatus: tracks =>
            tracks.map(track => ({ ...track, playable: true })),
        },
      });
      const data = await api.search({ keywords: 'test', type: 1 });
      assert.strictEqual(requests[0].url, '/cloudsearch');
      assert.strictEqual(requests[0].rejectOnError, true);
      assert.strictEqual(data.result.songs[0].playable, true);
      for (const type of [10, 100, 1000, 1004, 1002, 1018]) {
        await api.search({ keywords: 'test', type });
        assert.strictEqual(requests[requests.length - 1].url, '/search');
      }
      for (response of [
        undefined,
        { code: 503, msg: 'unavailable' },
        { code: 200 },
      ]) {
        await assert.rejects(api.search({ keywords: 'test' }));
      }
      response = { code: 200, result: { songCount: 0 } };
      assert.strictEqual(
        (await api.search({ keywords: 'empty' })).result.songCount,
        0
      );
    }
  );

  await check(
    'error propagation is opt-in; shared callers retain existing behavior',
    async () => {
      let rejectResponse;
      let ended = 0;
      load('src/utils/request.js', {
        '@/utils/auth': { getCookie() {}, isNeteaseUrlLoggedIn: () => false },
        '@/utils/globalLoading': {
          startGlobalLoading() {},
          endGlobalLoading: () => ended++,
        },
        axios: {
          create: () => ({
            interceptors: {
              request: { use() {} },
              response: {
                use: (_, reject) => {
                  rejectResponse = reject;
                },
              },
            },
          }),
        },
      });
      const failure = new Error('offline');
      failure.config = { rejectOnError: true };
      await assert.rejects(rejectResponse(failure), /offline/);
      failure.config = {};
      assert.strictEqual(await rejectResponse(failure), undefined);
      assert.strictEqual(ended, 2);
    }
  );

  await check(
    'fast categories render before slow ones; partial failure stays retryable',
    async () => {
      const pending = new Map();
      const page = view('src/views/search.vue', {
        search: ({ type }) => {
          const request = deferred();
          pending.set(type, request);
          return request.promise;
        },
      });
      page.activeKeyword = 'test';
      const loading = page.getData();
      assert.strictEqual(page.loading, true);
      pending.get(1).resolve({ result: { songs: [{ id: 7 }] } });
      await tick();
      assert.strictEqual(page.tracks[0].id, 7);
      assert.strictEqual(page.loading, true);
      pending.get(100).resolve({ result: { artists: [] } });
      pending.get(10).resolve({ result: { albums: [] } });
      pending.get(1000).resolve({ result: { playlists: [] } });
      pending.get(1004).reject(new Error('offline'));
      await loading;
      assert.strictEqual(page.loading, false);
      assert.strictEqual(page.show, true);
      assert.strictEqual(page.haveResult, true);
      assert.deepStrictEqual(Array.from(page.failedTypes), ['musicVideos']);
    }
  );

  await check('failed searches finish and retry the same keyword', async () => {
    let failed = true;
    let calls = 0;
    const page = view('src/views/search.vue', {
      search: async () => {
        calls++;
        if (failed) throw new Error('offline');
        return { result: {} };
      },
    });
    page.keywordInput = page.activeKeyword = 'test';
    await page.getData();
    assert.strictEqual(page.failedTypes.length, 5);
    assert.strictEqual(page.show, true);
    assert.strictEqual(page.loading, false);
    failed = false;
    page.submitSearch();
    await tick();
    assert.strictEqual(calls, 10);
    assert.strictEqual(page.failedTypes.length, 0);
  });

  await check(
    'leaving a cached page invalidates pending results and stale suggestions',
    async () => {
      const request = deferred();
      const suggestion = deferred();
      const page = view('src/views/search.vue', {
        search: () => request.promise,
        searchSuggest: () => suggestion.promise,
      });
      page.activeKeyword = 'old';
      const loading = page.getData();
      const suggesting = page.loadSearchSuggest('old');
      page.cancelSearch();
      request.resolve({ result: { songs: [{ id: 1 }], artists: [{ id: 2 }] } });
      suggestion.resolve({ result: { songs: [{ name: 'old suggestion' }] } });
      await Promise.all([loading, suggesting]);
      assert.strictEqual(page.tracks.length, 0);
      assert.strictEqual(page.artists.length, 0);
      assert.strictEqual(page.suggestKeywords.length, 0);
      assert.strictEqual(page.loading, false);
    }
  );

  await check(
    'IME confirmation, storage failure and escaped category navigation',
    async () => {
      const navigations = [];
      const page = view('src/views/search.vue', {});
      page.$router.push = route => navigations.push(route);
      page.keywordInput = 'AC/DC & #1?';
      page.isComposing = true;
      page.submitSearch();
      assert.strictEqual(navigations.length, 0);
      page.isComposing = false;
      page.submitSearch({ isComposing: true });
      assert.strictEqual(navigations.length, 0);
      storage.setItem = () => {
        throw new Error('storage full');
      };
      page.submitSearch();
      storage.setItem = () => {};
      assert.strictEqual(navigations[0].query.q, 'AC/DC & #1?');
      page.activeKeyword = 'AC/DC & #1?';
      const Router = require('vue-router');
      const router = new Router({
        routes: [{ name: 'searchType', path: '/search/:keywords/:type' }],
      });
      const route = router.resolve(page.searchTypeRoute('tracks'));
      assert.strictEqual(route.route.params.keywords, 'AC/DC & #1?');
      assert.ok(route.href.includes('AC%2FDC'));
      page.hotKeywords = ['hot'];
      page.keywordInput = 'new';
      page.isInputFocused = true;
      assert.strictEqual(page.showSuggestionPanel, true);
      page.dismissSuggestions();
      assert.strictEqual(page.showSuggestionPanel, false);
    }
  );

  await check(
    'cached search pages restore the keyword and refresh history',
    async () => {
      let requests = 0;
      const page = view('src/views/search.vue', {
        search: async () => {
          requests++;
          return { result: {} };
        },
      });
      page.activeKeyword = 'original';
      page.keywordInput = 'edited before leaving';
      page.isComposing = true;
      page.show = true;
      page.tracks = [{ id: 1 }];
      page.$options.deactivated.call(page);
      assert.strictEqual(page.isComposing, false);
      storage.getItem = () => JSON.stringify(['latest search']);
      page.$options.activated.call(page);
      storage.getItem = () => null;
      assert.strictEqual(page.keywordInput, 'original');
      assert.strictEqual(page.historyKeywords[0], 'latest search');
      assert.strictEqual(page.tracks[0].id, 1);
      assert.strictEqual(requests, 0);
    }
  );

  await check(
    'pagination blocks duplicate requests and retains earlier results after failure',
    async () => {
      const pending = [];
      const page = view('src/views/searchType.vue', {
        search: params => {
          const request = deferred();
          pending.push({ ...request, params });
          return request.promise;
        },
      });
      page.$route.params = { keywords: 'test', type: 'tracks' };
      const first = page.fetchData();
      await page.fetchData();
      assert.strictEqual(pending.length, 1);
      pending[0].resolve({
        result: {
          songs: Array.from({ length: 30 }, (_, id) => ({ id })),
          songCount: 65,
        },
      });
      await first;
      const second = page.fetchData();
      assert.strictEqual(pending[1].params.offset, 30);
      pending[1].reject(new Error('offline'));
      await second;
      assert.strictEqual(page.result.length, 30);
      assert.strictEqual(page.offset, 30);
      assert.strictEqual(page.failed, true);
      const retry = page.fetchData();
      assert.strictEqual(pending[2].params.offset, 30);
      pending[2].resolve({
        result: {
          songs: Array.from({ length: 30 }, (_, id) => ({ id: id + 25 })),
          songCount: 65,
        },
      });
      await retry;
      assert.strictEqual(page.result.length, 55);
      assert.strictEqual(page.offset, 60);
      assert.strictEqual(page.failed, false);
      const last = page.fetchData();
      pending[3].resolve({ result: { songs: [], songCount: 65 } });
      await last;
      assert.strictEqual(page.hasMore, false);
      await page.fetchData();
      assert.strictEqual(pending.length, 4);
    }
  );

  await check(
    'late category responses cannot overwrite a deactivated page',
    async () => {
      const pending = deferred();
      const page = view('src/views/searchType.vue', {
        search: () => pending.promise,
      });
      page.$route.params = { keywords: 'old', type: 'tracks' };
      const loading = page.fetchData();
      page.cancelSearch();
      pending.resolve({ result: { songs: [{ id: 1 }], songCount: 1 } });
      await loading;
      assert.strictEqual(page.result.length, 0);
      assert.strictEqual(page.offset, 0);
      assert.strictEqual(page.loading, false);
    }
  );

  console.log(`Search regression checks passed (${checks} scenarios).`);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
