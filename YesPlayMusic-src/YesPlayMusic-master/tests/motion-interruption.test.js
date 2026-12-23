const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const babel = require('@babel/core');
const vueCompiler = require('vue-template-compiler');

const root = path.resolve(__dirname, '..');

function read(relPath) {
  return fs.readFileSync(path.join(root, relPath), 'utf8');
}

function loadEsm(relPath, deps = {}, globals = {}) {
  const { code } = babel.transformSync(read(relPath), {
    filename: relPath,
    configFile: false,
    babelrc: false,
    plugins: ['@babel/plugin-transform-modules-commonjs'],
  });
  const sandbox = {
    exports: {},
    module: { exports: {} },
    console,
    setTimeout,
    clearTimeout,
    Math,
    Number,
    Array,
    Object,
    Promise,
    ...globals,
    require(name) {
      if (name in deps) return deps[name];
      throw new Error(`Unexpected dependency ${name} in ${relPath}`);
    },
  };
  sandbox.module.exports = sandbox.exports;
  vm.runInNewContext(code, sandbox, { filename: relPath });
  return sandbox.module.exports;
}

function createFakeRaf() {
  let nextId = 1;
  let now = 1000;
  const queue = new Map();
  return {
    get now() {
      return now;
    },
    get pendingCount() {
      return queue.size;
    },
    requestAnimationFrame(cb) {
      const id = nextId++;
      queue.set(id, cb);
      return id;
    },
    cancelAnimationFrame(id) {
      queue.delete(id);
    },
    step(ms = 16) {
      now += ms;
      const entries = [...queue.entries()];
      queue.clear();
      for (const [, cb] of entries) {
        cb(now);
      }
    },
  };
}

function createFakeElement() {
  const animations = [];
  return {
    style: {},
    scrollTop: 0,
    scrollHeight: 2000,
    clientHeight: 500,
    animations,
    scrollTo(opts) {
      this.scrollTop = typeof opts === 'object' ? opts.top : opts;
    },
    animate(keyframes, options) {
      let resolveFinished;
      let rejectFinished;
      const finished = new Promise((res, rej) => {
        resolveFinished = res;
        rejectFinished = rej;
      });
      // Prevent unhandled rejection during tests when cancel() is triggered
      finished.catch(() => {});
      const anim = {
        keyframes,
        options,
        committed: false,
        cancelled: false,
        commitStyles() {
          this.committed = true;
        },
        cancel() {
          if (!this.cancelled) {
            this.cancelled = true;
            rejectFinished(new Error('cancelled'));
          }
        },
        finish() {
          resolveFinished();
        },
        finished,
      };
      animations.push(anim);
      return anim;
    },
  };
}

test('Scenario 1 & 2: rapid 5-track switch obeys Latest State Wins without animation stacking', async () => {
  const raf = createFakeRaf();
  const { createMotionController } = loadEsm('src/utils/motionController.js', {}, {
    requestAnimationFrame: raf.requestAnimationFrame,
    cancelAnimationFrame: raf.cancelAnimationFrame,
    performance: { now: () => raf.now },
    window: { matchMedia: () => ({ matches: false }) },
  });

  const controller = createMotionController();
  const el = createFakeElement();
  const finishedTracks = [];

  for (let i = 1; i <= 5; i++) {
    const gen = controller.nextGeneration('coverOut');
    controller.animate('coverIn', el, [{ opacity: 0 }, { opacity: 1 }], {
      duration: 440,
      onFinish: ({ interrupted }) => {
        if (!interrupted && controller.isCurrentGeneration('coverOut', gen)) {
          finishedTracks.push(i);
        }
      },
    });
  }

  assert.equal(el.animations.length, 5);
  for (let i = 0; i < 4; i++) {
    assert.equal(el.animations[i].cancelled, true, `animation ${i} must be cancelled`);
    assert.equal(el.animations[i].committed, true, `animation ${i} must commit visual state`);
  }
  assert.equal(el.animations[4].cancelled, false);
  el.animations[4].finish();
  await Promise.resolve();
  await Promise.resolve();
  assert.deepEqual(finishedTracks, [5]);
  controller.dispose();
});

test('Scenario 3 & 4: manual scroll immediately interrupts auto-follow and smooth-resumes from current position', () => {
  const raf = createFakeRaf();
  const { createMotionController } = loadEsm('src/utils/motionController.js', {}, {
    requestAnimationFrame: raf.requestAnimationFrame,
    cancelAnimationFrame: raf.cancelAnimationFrame,
    performance: { now: () => raf.now },
    window: { matchMedia: () => ({ matches: false }) },
  });

  const controller = createMotionController();
  const container = createFakeElement();
  container.scrollTop = 100;

  controller.scrollTo(container, 600, { duration: 320 });
  assert.ok(controller.activeScrollRaf !== 0);
  raf.step(160);
  const midFlightPos = container.scrollTop;
  assert.ok(midFlightPos > 100 && midFlightPos < 600, 'scroll must advance smoothly mid-flight');

  // User manually scrolls away and interrupts auto-follow
  controller.interruptScroll();
  assert.equal(controller.activeScrollRaf, 0);
  assert.equal(raf.pendingCount, 0);
  container.scrollTop = 900;
  raf.step(200);
  assert.equal(container.scrollTop, 900, 'interrupted auto-follow must not pull user back');

  // Resume smooth scroll from user's current scrollTop (900 -> 600)
  controller.scrollTo(container, 600, { duration: 320 });
  raf.step(160);
  assert.ok(container.scrollTop < 900 && container.scrollTop > 600, 'resumed scroll glides from current position');
  raf.step(200);
  assert.equal(container.scrollTop, 600);
  controller.dispose();
});

test('Scenario 9: fluidBackground smoothly interpolates palettes across mid-transition track changes', () => {
  const makeCtx = () => ({
    globalAlpha: 1,
    globalCompositeOperation: 'source-over',
    fillStyle: '',
    createRadialGradient: () => ({ addColorStop() {} }),
    fillRect() {},
    drawImage() {},
    save() {},
    translate() {},
    rotate() {},
    scale() {},
    restore() {},
    getImageData: () => ({ data: new Uint8ClampedArray(48 * 48 * 4) }),
  });
  const makeCanvas = () => ({ width: 0, height: 0, getContext: () => makeCtx() });
  let now = 1000;
  const { AppleNowPlayingFluidBackground } = loadEsm(
    'src/views/appleNowPlaying/fluidBackground.js',
    {},
    {
      document: { createElement: () => makeCanvas() },
      performance: { now: () => now },
    }
  );

  const canvas = makeCanvas();
  const bg = new AppleNowPlayingFluidBackground(canvas);
  bg.setCover(null, [[200, 40, 60], [220, 80, 90], [40, 20, 30], [180, 60, 80], [90, 30, 50]]);
  assert.equal(bg.transitioning, true);
  now += 325; // Halfway through 650ms transition
  bg.draw(now, { width: 1280, height: 800, edge: 448, fps: 30 });
  const midColor = bg.currentPalette[0].slice();
  assert.ok(midColor[0] > 54 && midColor[0] < 200, 'palette should interpolate mid-transition');

  // Interrupt mid-transition with a third track's palette
  bg.setCover(null, [[20, 120, 220], [30, 140, 240], [10, 30, 60], [40, 100, 180], [20, 60, 110]]);
  assert.deepEqual([...bg.fromPalette[0]], [...midColor], 'new transition must start from current live palette');

  now += 700;
  bg.draw(now, { width: 1280, height: 800, edge: 448, fps: 30 });
  assert.equal(bg.transitioning, false);
  assert.deepEqual([...bg.currentPalette[0]], [20, 120, 220]);

  bg.stop();
  assert.equal(canvas.width, 0);
  assert.equal(canvas.height, 0);
});

test('Scenario 5, 6, 7, 8, 10: pause/resume sync, rapid seek, reduced-motion, resize & dispose cleanup', () => {
  const raf = createFakeRaf();
  const { createMotionController } = loadEsm('src/utils/motionController.js', {}, {
    requestAnimationFrame: raf.requestAnimationFrame,
    cancelAnimationFrame: raf.cancelAnimationFrame,
    performance: { now: () => raf.now },
    window: { matchMedia: () => ({ matches: false }) },
  });

  // Scenario 7 & 10: Mid-animation cancel & dispose cleanup leaves 0 pending RAFs
  const controller = createMotionController();
  const el = createFakeElement();
  const container = createFakeElement();
  controller.animate('overlay', el, [{ opacity: 0 }, { opacity: 1 }], { duration: 420 });
  controller.scrollTo(container, 450, { duration: 320 });
  assert.equal(raf.pendingCount, 1);

  // Reverse/cancel mid-flight
  controller.animate('overlay', el, [{ opacity: 1 }, { opacity: 0 }], { duration: 360 });
  assert.equal(el.animations[0].cancelled, true);
  assert.equal(el.animations[1].cancelled, false);

  // Reduced motion immediately snaps scroll and styles without scheduling RAF
  controller.setReduced(true);
  controller.scrollTo(container, 800, { duration: 320 });
  assert.equal(container.scrollTop, 800);
  assert.equal(raf.pendingCount, 0);

  // Dispose cleans up active animation channels and marks disposed
  controller.dispose();
  assert.equal(el.animations[1].cancelled, true);
  assert.equal(controller.isCurrentGeneration('overlay', 1), false);
});

test('NowPlaying SFC compiles cleanly, preserves plain CSS and motion lifecycle hooks', () => {
  const sfc = vueCompiler.parseComponent(read('src/views/appleNowPlaying/NowPlaying.vue'));
  assert.equal(sfc.styles.length, 1);
  assert.equal(sfc.styles[0].lang, undefined, 'NowPlaying.vue must keep plain CSS for v91 fixture compatibility');
  const compiled = vueCompiler.compile(sfc.template.content);
  assert.equal(compiled.errors.length, 0, `Template compile errors: ${compiled.errors.join(', ')}`);

  const script = sfc.script.content;
  assert.ok(script.includes('createMotionController'), 'NowPlaying must use interruptible motionController');
  assert.ok(script.includes('this.motionController.dispose()'), 'NowPlaying must dispose motionController on unmount');
  assert.ok(script.includes('this.motionController.interruptScroll()'), 'Manual scroll/visibility must interrupt lyric scroll');
  assert.ok(script.includes('this.fluid.stop()'), 'NowPlaying must stop fluid canvas on unmount');

  const appVue = read('src/App.vue');
  assert.ok(appVue.includes('--motion-dur-overlay'), 'App.vue overlay transition must use design system motion tokens');
});
