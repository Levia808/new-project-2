/* SPDX-License-Identifier: AGPL-3.0-only
 * Derived from AppleNowPlaying by cello, Cellophane233/AppleNowPlaying
 * Source revision: fe69a72c1e7e5fac73ed4c19f20603d1dea11665; see LICENSE in this directory.
 * Modified for Aria; no BetterNCM or host DOM integration.
 */
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const DEFAULT_PALETTE = [
  [54, 48, 72],
  [78, 66, 98],
  [30, 28, 42],
  [92, 68, 86],
  [44, 42, 62],
];

function mixPalette(from, to, t) {
  return to.map((targetRgb, index) => {
    const startRgb = from[index] || targetRgb;
    return [
      Math.round(startRgb[0] + (targetRgb[0] - startRgb[0]) * t),
      Math.round(startRgb[1] + (targetRgb[1] - startRgb[1]) * t),
      Math.round(startRgb[2] + (targetRgb[2] - startRgb[2]) * t),
    ];
  });
}

function easeOutCubic(t) {
  const inv = 1 - t;
  return 1 - inv * inv * inv;
}

// A small Canvas2D surface is scaled by the compositor. Sampling the cover
// once keeps fluid frames independent from image loading and color analysis.
// Supports smooth, interruptible palette interpolation across rapid track switches.
export class AppleNowPlayingFluidBackground {
  constructor(canvas) {
    this.canvas = canvas;
    this.context = canvas.getContext('2d', { alpha: false });
    this.cover = document.createElement('canvas');
    this.cover.width = this.cover.height = 48;
    this.coverContext = this.cover.getContext('2d');
    this.stamps = [];
    this.nextFrame = 0;
    this.phase = 0;
    this.lastFrame = 0;
    this.dirty = true;
    this.colors = ['#363048', '#4E4262', '#1E1C2A'];
    this.currentPalette = DEFAULT_PALETTE.map(rgb => rgb.slice());
    this.fromPalette = DEFAULT_PALETTE.map(rgb => rgb.slice());
    this.targetPalette = DEFAULT_PALETTE.map(rgb => rgb.slice());
    this.transitionStart = 0;
    this.transitionDuration = 650;
    this.transitioning = false;
    this._rebuildStamps(this.currentPalette);
  }

  _rebuildStamps(paletteRgb) {
    this.stamps = paletteRgb
      .map(rgb => {
        const color = `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
        const tile = document.createElement('canvas');
        tile.width = tile.height = 144;
        const ctx = tile.getContext('2d');
        if (!ctx) return null;
        const gradient = ctx.createRadialGradient(72, 72, 0, 72, 72, 72);
        gradient.addColorStop(0, color);
        gradient.addColorStop(0.32, color);
        gradient.addColorStop(1, 'transparent');
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, 144, 144);
        return tile;
      })
      .filter(Boolean);
    this.colors = paletteRgb.slice(0, 3).map(rgb => `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`);
  }

  setCover(image, colors) {
    let nextPalette = DEFAULT_PALETTE.map(rgb => rgb.slice());
    if (Array.isArray(colors) && colors.length >= 3) {
      nextPalette = colors.map(rgb => (Array.isArray(rgb) ? rgb.slice() : [54, 48, 72]));
    }
    if (image && this.coverContext) {
      try {
        // Reset origin-clean state after a non-CORS cover before sampling the next one.
        this.cover.width = 48;
        this.coverContext.drawImage(image, 0, 0, 48, 48);
        const pixels = this.coverContext.getImageData(0, 0, 48, 48).data;
        const tiles = [];
        for (let y = 0; y < 48; y += 8) {
          for (let x = 0; x < 48; x += 8) {
            const rgb = [0, 0, 0];
            for (let dy = 0; dy < 8; dy++) {
              for (let dx = 0; dx < 8; dx++) {
                const k = 4 * ((y + dy) * 48 + x + dx);
                for (let c = 0; c < 3; c++) rgb[c] += pixels[k + c] / 64;
              }
            }
            tiles.push(rgb);
          }
        }
        const luma = rgb => 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
        tiles.sort((a, b) => luma(a) - luma(b));
        const chosen = [tiles[4], tiles[28]];
        while (chosen.length < 5) {
          const distance = rgb =>
            Math.min(...chosen.map(p => rgb.reduce((sum, ch, c) => sum + (ch - p[c]) ** 2, 0)));
          chosen.push(tiles.reduce((best, rgb) => (distance(rgb) > distance(best) ? rgb : best)));
        }
        nextPalette = chosen.map(rgb => {
          const brightness = luma(rgb);
          const gain = Math.min(0.93, 138 / Math.max(1, brightness));
          return rgb.map(ch =>
            Math.round(clamp(7 + (brightness + 1.12 * (ch - brightness)) * gain, 0, 255))
          );
        });
      } catch (_) {
        /* Reading some local cover origins is restricted. */
      }
    }

    // Latest State Wins: start interpolation from current live visual palette.
    this.fromPalette = this.currentPalette.map(rgb => rgb.slice());
    this.targetPalette = nextPalette;
    this.transitionStart = typeof performance !== 'undefined' ? performance.now() : 0;
    this.transitioning = true;
    this.dirty = true;
  }

  invalidate() {
    this.dirty = true;
    this.lastFrame = 0;
  }

  stop() {
    this.lastFrame = this.nextFrame = 0;
    this.transitioning = false;
    this.canvas.width = this.canvas.height = 0;
    this.stamps.length = 0;
    this.dirty = true;
  }

  draw(time, { width: viewportWidth, height: viewportHeight, edge, fps }) {
    if (!this.context || !viewportWidth || !viewportHeight) return;

    if (this.transitioning) {
      const elapsed = Math.max(0, time - this.transitionStart);
      const rawT = fps === 0 ? 1 : Math.min(1, elapsed / this.transitionDuration);
      const eased = easeOutCubic(rawT);
      this.currentPalette = mixPalette(this.fromPalette, this.targetPalette, eased);
      this._rebuildStamps(this.currentPalette);
      if (rawT >= 1) {
        this.transitioning = false;
      }
      this.dirty = true;
    }

    const moving = fps > 0 || this.transitioning;
    if (!this.dirty && (!moving || time + 0.5 < this.nextFrame)) return;
    const effectiveFps = fps > 0 ? fps : this.transitioning ? 30 : 0;
    const interval = effectiveFps ? 1000 / effectiveFps : 0;
    this.nextFrame =
      interval && this.nextFrame > time - interval ? this.nextFrame + interval : time + interval;
    const ratio = viewportWidth / viewportHeight;
    const width = ratio >= 1 ? edge : Math.max(1, Math.round(edge * ratio));
    const height = ratio >= 1 ? Math.max(1, Math.round(edge / ratio)) : edge;
    if (this.canvas.width !== width || this.canvas.height !== height) {
      this.canvas.width = width;
      this.canvas.height = height;
    }
    if (fps > 0 && this.lastFrame) this.phase += Math.min(500, time - this.lastFrame) / 1000;
    this.lastFrame = time;
    this.dirty = false;
    const ctx = this.context;
    const phase = this.phase;
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = this.colors[2] || '#1E1C2A';
    ctx.fillRect(0, 0, width, height);
    const extent = Math.max(width, height);
    this.stamps.forEach((tile, i) => {
      const phaseX = phase * (0.12 + i * 0.014) + i * 2.4;
      const phaseY = phase * (0.105 + i * 0.01) + i * 1.67;
      const x = width * (0.5 + 0.46 * Math.cos(phaseX));
      const y = height * (0.5 + 0.44 * Math.sin(phaseY));
      const radius = extent * (0.62 + 0.1 * Math.sin(phaseY + 0.7));
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(0.5 * Math.sin(phaseX * 0.66 + i));
      ctx.scale(1.3, 0.78 + 0.12 * Math.sin(phaseY));
      ctx.drawImage(tile, -radius, -radius, 2 * radius, 2 * radius);
      ctx.restore();
    });
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
  }
}
