/**
 * Interruptible Motion Design System Controller
 * - Latest State Wins: every named channel tracks a monotonic generation token and active Animation/RAF handle.
 * - Supports mid-flight cancellation, reversal, and retargeting from current visual state.
 * - Separates visual animation state from authoritative audio/player state.
 * - Respects prefers-reduced-motion and cleans up all handles on dispose().
 */

export const MOTION_TOKENS = Object.freeze({
  durations: Object.freeze({
    hover: 130,
    icon: 160,
    lyricGlow: 200,
    lyricLine: 320,
    cover: 440,
    background: 650,
    overlay: 420,
    layout: 360,
  }),
  easing: Object.freeze({
    enter: 'cubic-bezier(0.22, 1, 0.36, 1)',
    exit: 'cubic-bezier(0.4, 0, 1, 1)',
    switch: 'cubic-bezier(0.2, 0, 0, 1)',
  }),
});

function easeOutCubic(t) {
  const inv = 1 - t;
  return 1 - inv * inv * inv;
}

export function createMotionController(options = {}) {
  const channels = new Map();
  let disposed = false;
  let reduced = Boolean(options.reduced);
  let activeScrollRaf = 0;
  let scrollGeneration = 0;

  function isReduced() {
    if (reduced) return true;
    if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
      try {
        return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      } catch {
        return false;
      }
    }
    return false;
  }

  function setReduced(value) {
    reduced = Boolean(value);
  }

  function cancelChannel(channel) {
    const entry = channels.get(channel);
    if (!entry) return;
    entry.generation += 1;
    if (entry.animation) {
      try {
        if (typeof entry.animation.commitStyles === 'function') {
          entry.animation.commitStyles();
        }
      } catch {
        // Element may be disconnected or animation not commit-ready.
      }
      try {
        entry.animation.cancel();
      } catch {
        // Ignore cancellation errors on torn-down animations.
      }
      entry.animation = null;
    }
    if (entry.raf) {
      cancelAnimationFrame(entry.raf);
      entry.raf = 0;
    }
  }

  /**
   * Animate an element on a named channel using Web Animations API when available.
   * Any prior animation on the same channel is immediately cancelled from its current
   * visual state (via commitStyles + cancel) so the new animation retargets smoothly.
   */
  function animate(channel, element, keyframes, config = {}) {
    if (disposed || !element) return null;
    let entry = channels.get(channel);
    if (!entry) {
      entry = { generation: 0, animation: null, raf: 0 };
      channels.set(channel, entry);
    }
    cancelChannel(channel);
    const generation = entry.generation;
    const duration = isReduced()
      ? 1
      : Math.max(1, Number(config.duration) || MOTION_TOKENS.durations.layout);
    const easing = config.easing || MOTION_TOKENS.easing.switch;
    const fill = config.fill || 'both';

    if (typeof element.animate !== 'function' || isReduced()) {
      const finalFrame = Array.isArray(keyframes) ? keyframes[keyframes.length - 1] : null;
      if (finalFrame && element.style) {
        for (const [prop, val] of Object.entries(finalFrame)) {
          element.style[prop] = val;
        }
      }
      if (typeof config.onFinish === 'function' && entry.generation === generation) {
        config.onFinish({ interrupted: false, generation });
      }
      return null;
    }

    const anim = element.animate(keyframes, { duration, easing, fill });
    entry.animation = anim;

    const finalize = interrupted => {
      if (entry.animation === anim) entry.animation = null;
      if (entry.generation !== generation || disposed) return;
      if (!interrupted && typeof anim.commitStyles === 'function') {
        try {
          anim.commitStyles();
        } catch {
          // Ignore if target is hidden or detached.
        }
      }
      if (!interrupted) {
        try {
          anim.cancel();
        } catch {
          // Ignore
        }
      }
      if (typeof config.onFinish === 'function') {
        config.onFinish({ interrupted, generation });
      }
    };

    if (anim && typeof anim.finished?.then === 'function') {
      anim.finished.then(
        () => finalize(false),
        () => finalize(true)
      );
    } else if (anim) {
      anim.onfinish = () => finalize(false);
      anim.oncancel = () => finalize(true);
    }

    return anim;
  }

  /**
   * Interruptible smooth scroll using a single RAF loop.
   * Starts from the container's current scrollTop and immediately yields on interruptScroll().
   */
  function scrollTo(container, targetTop, config = {}) {
    if (disposed || !container) return;
    interruptScroll();
    const generation = ++scrollGeneration;
    const maxScroll = Math.max(0, (container.scrollHeight || 0) - (container.clientHeight || 0));
    const clampedTarget = Math.min(maxScroll, Math.max(0, targetTop));
    const startTop = Number(container.scrollTop) || 0;
    const delta = clampedTarget - startTop;

    if (config.instant || isReduced() || Math.abs(delta) < 1) {
      if (typeof container.scrollTo === 'function') {
        container.scrollTo({ top: clampedTarget, behavior: 'auto' });
      } else {
        container.scrollTop = clampedTarget;
      }
      return;
    }

    const duration = Math.min(480, Math.max(220, Number(config.duration) || MOTION_TOKENS.durations.lyricLine));
    const startTime = typeof performance !== 'undefined' ? performance.now() : Date.now();

    const step = now => {
      if (disposed || scrollGeneration !== generation) {
        activeScrollRaf = 0;
        return;
      }
      const elapsed = now - startTime;
      const t = Math.min(1, Math.max(0, elapsed / duration));
      const nextTop = startTop + delta * easeOutCubic(t);
      if (typeof container.scrollTo === 'function') {
        container.scrollTo({ top: nextTop, behavior: 'auto' });
      } else {
        container.scrollTop = nextTop;
      }
      if (t < 1) {
        activeScrollRaf = requestAnimationFrame(step);
      } else {
        activeScrollRaf = 0;
      }
    };

    activeScrollRaf = requestAnimationFrame(step);
  }

  function interruptScroll() {
    scrollGeneration += 1;
    if (activeScrollRaf) {
      cancelAnimationFrame(activeScrollRaf);
      activeScrollRaf = 0;
    }
  }

  function nextGeneration(channel) {
    let entry = channels.get(channel);
    if (!entry) {
      entry = { generation: 0, animation: null, raf: 0 };
      channels.set(channel, entry);
    }
    cancelChannel(channel);
    return entry.generation;
  }

  function isCurrentGeneration(channel, generation) {
    const entry = channels.get(channel);
    return !disposed && Boolean(entry && entry.generation === generation);
  }

  function dispose() {
    disposed = true;
    interruptScroll();
    for (const channel of channels.keys()) {
      cancelChannel(channel);
    }
    channels.clear();
  }

  return {
    animate,
    cancelChannel,
    scrollTo,
    interruptScroll,
    nextGeneration,
    isCurrentGeneration,
    setReduced,
    isReduced,
    dispose,
    get activeScrollRaf() {
      return activeScrollRaf;
    },
  };
}
