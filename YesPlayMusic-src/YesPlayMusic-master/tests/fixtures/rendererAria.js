import Vue from 'vue';
import Vuex from 'vuex';
import { createAudioCache } from '@/utils/audioCache';
import NowPlaying from 'aria-now-playing';
import { lineAt, parseNativeLyrics } from '@/views/appleNowPlaying/nativeLyrics';

Vue.use(Vuex);
Vue.component('svg-icon', { render: h => h('span') });
const assert = (value, reason) => { if (!value) throw new Error(reason); };
const waitFrame = () => new Promise(resolve => requestAnimationFrame(resolve));
const blob = size => new Blob([new Uint8Array(size)]);

async function cacheTest() {
  const one = createAudioCache('isolated-test-cache');
  const two = createAudioCache('isolated-test-cache');
  try {
    await one.clear();
    await one.put({ id: 1 }, blob(6), 12);
    await new Promise(resolve => setTimeout(resolve, 16));
    await one.put({ id: 2 }, blob(6), 12);
    await new Promise(resolve => setTimeout(resolve, 16));
    assert((await one.get(1)).source.size === 6, 'blob was not committed');
    await one.put({ id: 3 }, blob(6), 12);
    assert(!(await two.has(2)) && (await two.has(1)), 'LRU did not evict the older access');
    await Promise.all([one.put({ id: 3 }, blob(3), 12), two.put({ id: 1 }, blob(2), 12)]);
    const stats = await two.stats();
    assert(stats.bytes === 5 && stats.length === 2, 'replacement or concurrent accounting is incorrect');
    assert(await two.put({ id: 4 }, blob(13), 12) === false, 'oversize blob was accepted');
    // Deliberately fail cloning the metadata after eviction has been scheduled.
    let rolledBack = false;
    try { await one.put({ id: 4, uncloneable: () => {} }, blob(12), 12); }
    catch { rolledBack = true; }
    assert(rolledBack && (await two.stats()).bytes === 5 && (await two.has(1)), 'failed transaction did not roll back');
    await two.trim(0);
    assert((await one.stats()).bytes === 0, 'trim was not visible through a second connection');
    await one.put({ id: 1 }, blob(2), 12);
    await one.clear();
    assert((await two.get(1)) === null && (await two.stats()).length === 0, 'clear returned before commit');
  } finally {
    one.close();
    two.close();
  }
}

function parseTest() {
  const lines = parseNativeLyrics({ lrc: { lyric: '[00:01.00]One\n[00:02.00]Two' }, tlyric: { lyric: '[00:01]First' }, romalrc: { lyric: '[00:02]Second' } });
  assert(lineAt(lines, 999) === -1 && lineAt(lines, 1000) === 0 && lineAt(lines, 2000) === 1, 'line lookup at timestamps');
  assert(lines[0].translation === 'First' && lines[1].roman === 'Second' && lines.every(line => !line.words.length), 'LRC fallback or sidecar alignment');
  const words = parseNativeLyrics({ yrc: { lyric: '[1000,900](1000,400,0)O(1400,500,0)ne' } });
  assert(words[0].words[1].time === 1400 && words[0].words[1].duration === 500, 'YRC lost authored word timings');
}

async function pageTest() {
  const pending = new Map();
  window.fixtureLyric = id => new Promise(resolve => pending.set(id, resolve));
  const seeks = [];
  let playToggles = 0;
  let clock = 1.5;
  const player = {
    currentTrack: { id: 1, name: 'OLD', dt: 6000 }, playbackGeneration: 1,
    progress: 0, playing: false, volume: .5, repeatMode: 'off', shuffle: false,
    playNextList: [3, 4], list: [1, 2], current: 0,
    seek(time) { if (time != null) { seeks.push(time); clock = time; } return clock; },
    playOrPause() { playToggles++; },
  };
  const store = new Vuex.Store({ state: { player, data: {} } });
  const root = new Vue({ store, render: h => h(NowPlaying) }).$mount('#fixture');
  const page = root.$children[0];
  const canvas = page.$refs.fluid;
  try {
    page.mode = 'eco'; // Paused playback must sync without a continuous RAF.
    player.currentTrack = { id: 2, name: 'NEW', dt: 6000 };
    player.playbackGeneration++;
    await Vue.nextTick();
    pending.get('2')({ yrc: { lyric: '[1000,900](1000,400,0)N(1400,500,0)ew\n[3000,600](3000,600,0)Second' } });
    await Vue.nextTick(); await waitFrame(); await Vue.nextTick();
    pending.get('1')({ lrc: { lyric: '[00:01]STALE' } });
    await Vue.nextTick(); await waitFrame();
    assert(page.lines[0].content === 'New' && page.currentLine === 0, 'stale lyric response or real clock not used');
    const fills = Array.from(page.$el.querySelectorAll('.anp-line.current .anp-word'), word => word.style.getPropertyValue('--fill'));
    assert(fills.join(',') === '100%,20%', 'word fill did not follow the paused playback clock: ' + fills.join(','));
    page.$el.querySelector('[data-line="1"]').click();
    await Vue.nextTick();
    assert(seeks[0] === 3 && page.currentLine === 1, 'click-to-seek did not use the host player');
    page.$el.querySelector('.anp-play').click();
    assert(playToggles === 1, 'play button did not call the host player');
    page.setPanel('queue');
    await Vue.nextTick();
    assert(page.queueItems[0].id === 3 && page.queueItems[1].id === 4, 'page does not show the authoritative queue');
    page.moveItem(page.queueItems[0], 1);
    await Vue.nextTick();
    assert(player.playNextList.join(',') === '4,3', 'queue reorder bypassed host state');
    assert(page.$refs.fluid.width > 0, 'fluid canvas did not render');
    if (document.querySelector('meta[name="aria-fixture-screenshot"]')) {
      page.setPanel('queue');
      page.mode = 'balanced';
      await Vue.nextTick();
      await waitFrame();
      await waitFrame();
      const captured = new Promise(resolve => { window.finishFixtureCapture = resolve; });
      window.resolveFixtureCaptureReady(true);
      await captured;
    }
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    document.dispatchEvent(new Event('visibilitychange'));
    assert(!page.visible && page.frame === 0, 'hidden page left an animation frame scheduled');
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
    document.dispatchEvent(new Event('visibilitychange'));
    assert(page.visible && page.position === 3000, 'foreground resumption did not resync position');
  } finally {
    root.$destroy();
    delete document.hidden;
  }
  assert(canvas.width === 0, 'closed page did not release the canvas');
}

window.fixtureCaptureReady = new Promise(resolve => { window.resolveFixtureCaptureReady = resolve; });
window.fixtureResult = (async () => {
  const results = { passed: [], failures: [] };
  for (const [name, test] of Object.entries({ cacheTest, parseTest, pageTest })) {
    try { await test(); results.passed.push(name); }
    catch (error) { results.failures.push({ name, message: error.message }); }
  }
  window.resolveFixtureCaptureReady(false);
  return results;
})();
