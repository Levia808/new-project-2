<template>
  <div ref="page" class="about-page" :class="{ 'is-leaving': isLeaving }">
    <div ref="bg" class="bg"></div>
    <div class="overlay"></div>

    <main
      ref="card"
      class="card"
      :class="{ 'is-active': isActive, 'is-flipped': isCardFlipped }"
      role="button"
      tabindex="0"
      @pointerenter="onCardEnter"
      @pointermove="onCardMove"
      @pointerleave="onCardLeave"
      @click="toggleCardFlip"
      @keydown.enter.prevent="toggleCardFlip"
      @keydown.space.prevent="toggleCardFlip"
    >
      <div class="card-inner">
        <section class="card-face card-front hero">
          <div class="avatar-wrap">
            <img
              class="avatar"
              src="D:/Blog/素材/IMG_7347.JPG"
              alt="Levia avatar"
            />
          </div>
          <div class="copy">
            <p class="eyebrow">About</p>
            <h1>Levia</h1>
            <p class="id">id: Levia</p>
          </div>
        </section>

        <section :key="logoRevealKey" class="card-face card-back">
          <div
            class="logo-reveal"
            :data-reveal="logoRevealKey"
            aria-label="ARIA"
          >
            <div class="logo-grid" aria-hidden="true">
              <span class="logo-shard shard-a"></span>
              <span class="logo-shard shard-r"></span>
              <span class="logo-shard shard-i"></span>
              <span class="logo-shard shard-a2"></span>
              <span class="logo-line line-top"></span>
              <span class="logo-line line-bottom"></span>
              <span class="logo-spark spark-left"></span>
              <span class="logo-spark spark-right"></span>
            </div>
            <div class="logo-word" aria-hidden="true">
              <span>A</span>
              <span>R</span>
              <span>I</span>
              <span>A</span>
            </div>
          </div>
        </section>
      </div>
    </main>
  </div>
</template>

<script>
export default {
  name: 'About',
  data() {
    return {
      isActive: false,
      isCardFlipped: false,
      logoRevealKey: 0,
      isLeaving: false,
      exitTimer: null,
      state: {
        waveSpeed: 0.05,
        waveFrequency: 3,
        waveAmplitude: 0.34,
        waveColor: [0.46, 0.74, 1.0],
        colorNum: 5,
        pixelSize: 2,
        disableAnimation: false,
      },
      bgRaf: 0,
      tiltRaf: 0,
      bgGl: null,
      bgProgram: null,
      bgCanvas: null,
      currentX: 0,
      currentY: 0,
      targetX: 0,
      targetY: 0,
      currentPullX: 0,
      currentPullY: 0,
      targetPullX: 0,
      targetPullY: 0,
      currentReveal: 0,
      targetReveal: 0,
      active: false,
      bgUniforms: null,
      resizeBackground: null,
    };
  },
  mounted() {
    document.addEventListener('copy', this.preventDefaultAction);
    document.addEventListener('cut', this.preventDefaultAction);
    document.addEventListener('selectstart', this.preventDefaultAction);
    document.addEventListener('contextmenu', this.preventDefaultAction);

    this.initBackground();
    window.addEventListener('resize', this.resizeBackground);
    window.addEventListener('keydown', this.handleKeydown);
  },
  beforeDestroy() {
    document.removeEventListener('copy', this.preventDefaultAction);
    document.removeEventListener('cut', this.preventDefaultAction);
    document.removeEventListener('selectstart', this.preventDefaultAction);
    document.removeEventListener('contextmenu', this.preventDefaultAction);
    window.removeEventListener('resize', this.resizeBackground);
    window.removeEventListener('keydown', this.handleKeydown);
    if (this.exitTimer) {
      window.clearTimeout(this.exitTimer);
      this.exitTimer = null;
    }
    this.teardownBackground();
  },
  methods: {
    handleKeydown(event) {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      this.closeAbout();
    },
    closeAbout() {
      if (this.isLeaving) return;
      this.isLeaving = true;
      this.exitTimer = window.setTimeout(() => {
        this.exitTimer = null;
        if (window.history.length > 1) {
          this.$router.back();
          return;
        }
        this.$router.push({ name: 'home' });
      }, 1000);
    },
    preventDefaultAction(event) {
      event.preventDefault();
    },
    toggleCardFlip() {
      if (this.isLeaving) return;
      this.isCardFlipped = !this.isCardFlipped;
      if (this.isCardFlipped) {
        this.logoRevealKey += 1;
      }
    },
    clamp(value, min, max) {
      return Math.max(min, Math.min(max, value));
    },
    vertexShader() {
      return `
attribute vec2 position;
attribute vec2 uv;
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position, 0.0, 1.0);
}
`;
    },
    fragmentShader() {
      return `
precision highp float;

uniform float time;
uniform vec2 resolution;
uniform float waveSpeed;
uniform float waveFrequency;
uniform float waveAmplitude;
uniform vec3 waveColor;
uniform float colorNum;
uniform float pixelSize;

varying vec2 vUv;

vec4 mod289(vec4 x) { return x - floor(x * (1.0/289.0)) * 289.0; }
vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
vec2 fade(vec2 t) { return t*t*t*(t*(t*6.0-15.0)+10.0); }

float cnoise(vec2 P) {
  vec4 Pi = floor(P.xyxy) + vec4(0.0,0.0,1.0,1.0);
  vec4 Pf = fract(P.xyxy) - vec4(0.0,0.0,1.0,1.0);
  Pi = mod289(Pi);
  vec4 ix = Pi.xzxz;
  vec4 iy = Pi.yyww;
  vec4 fx = Pf.xzxz;
  vec4 fy = Pf.yyww;
  vec4 i = permute(permute(ix) + iy);
  vec4 gx = fract(i * (1.0/41.0)) * 2.0 - 1.0;
  vec4 gy = abs(gx) - 0.5;
  vec4 tx = floor(gx + 0.5);
  gx = gx - tx;
  vec2 g00 = vec2(gx.x, gy.x);
  vec2 g10 = vec2(gx.y, gy.y);
  vec2 g01 = vec2(gx.z, gy.z);
  vec2 g11 = vec2(gx.w, gy.w);
  vec4 norm = taylorInvSqrt(vec4(dot(g00,g00), dot(g01,g01), dot(g10,g10), dot(g11,g11)));
  g00 *= norm.x; g01 *= norm.y; g10 *= norm.z; g11 *= norm.w;
  float n00 = dot(g00, vec2(fx.x, fy.x));
  float n10 = dot(g10, vec2(fx.y, fy.y));
  float n01 = dot(g01, vec2(fx.z, fy.z));
  float n11 = dot(g11, vec2(fx.w, fy.w));
  vec2 fade_xy = fade(Pf.xy);
  vec2 n_x = mix(vec2(n00, n01), vec2(n10, n11), fade_xy.x);
  return 2.3 * mix(n_x.x, n_x.y, fade_xy.y);
}

const int OCTAVES = 8;
float fbm(vec2 p) {
  float value = 0.0;
  float amp = 1.0;
  float freq = waveFrequency;
  for (int i = 0; i < OCTAVES; i++) {
    value += amp * abs(cnoise(p));
    p *= freq;
    amp *= waveAmplitude;
  }
  return value;
}

float pattern(vec2 p) {
  vec2 p2 = p - time * waveSpeed;
  return fbm(p - fbm(p + fbm(p2)));
}

float getBayerValue(int x, int y) {
  if (y == 0) {
    if (x == 0) return 0.0/64.0;
    if (x == 1) return 48.0/64.0;
    if (x == 2) return 12.0/64.0;
    if (x == 3) return 60.0/64.0;
    if (x == 4) return 3.0/64.0;
    if (x == 5) return 51.0/64.0;
    if (x == 6) return 15.0/64.0;
    if (x == 7) return 63.0/64.0;
  } else if (y == 1) {
    if (x == 0) return 32.0/64.0;
    if (x == 1) return 16.0/64.0;
    if (x == 2) return 44.0/64.0;
    if (x == 3) return 28.0/64.0;
    if (x == 4) return 35.0/64.0;
    if (x == 5) return 19.0/64.0;
    if (x == 6) return 47.0/64.0;
    if (x == 7) return 31.0/64.0;
  } else if (y == 2) {
    if (x == 0) return 8.0/64.0;
    if (x == 1) return 56.0/64.0;
    if (x == 2) return 4.0/64.0;
    if (x == 3) return 52.0/64.0;
    if (x == 4) return 11.0/64.0;
    if (x == 5) return 59.0/64.0;
    if (x == 6) return 7.0/64.0;
    if (x == 7) return 55.0/64.0;
  } else if (y == 3) {
    if (x == 0) return 40.0/64.0;
    if (x == 1) return 24.0/64.0;
    if (x == 2) return 36.0/64.0;
    if (x == 3) return 20.0/64.0;
    if (x == 4) return 43.0/64.0;
    if (x == 5) return 27.0/64.0;
    if (x == 6) return 39.0/64.0;
    if (x == 7) return 23.0/64.0;
  } else if (y == 4) {
    if (x == 0) return 2.0/64.0;
    if (x == 1) return 50.0/64.0;
    if (x == 2) return 14.0/64.0;
    if (x == 3) return 62.0/64.0;
    if (x == 4) return 1.0/64.0;
    if (x == 5) return 49.0/64.0;
    if (x == 6) return 13.0/64.0;
    if (x == 7) return 61.0/64.0;
  } else if (y == 5) {
    if (x == 0) return 34.0/64.0;
    if (x == 1) return 18.0/64.0;
    if (x == 2) return 46.0/64.0;
    if (x == 3) return 30.0/64.0;
    if (x == 4) return 33.0/64.0;
    if (x == 5) return 17.0/64.0;
    if (x == 6) return 45.0/64.0;
    if (x == 7) return 29.0/64.0;
  } else if (y == 6) {
    if (x == 0) return 10.0/64.0;
    if (x == 1) return 58.0/64.0;
    if (x == 2) return 6.0/64.0;
    if (x == 3) return 54.0/64.0;
    if (x == 4) return 9.0/64.0;
    if (x == 5) return 57.0/64.0;
    if (x == 6) return 5.0/64.0;
    if (x == 7) return 53.0/64.0;
  } else if (y == 7) {
    if (x == 0) return 42.0/64.0;
    if (x == 1) return 26.0/64.0;
    if (x == 2) return 38.0/64.0;
    if (x == 3) return 22.0/64.0;
    if (x == 4) return 41.0/64.0;
    if (x == 5) return 25.0/64.0;
    if (x == 6) return 37.0/64.0;
    if (x == 7) return 21.0/64.0;
  }
  return 0.0;
}

vec3 dither(vec2 uv, vec3 color) {
  vec2 scaledCoord = floor(uv * resolution / pixelSize);
  int x = int(mod(scaledCoord.x, 8.0));
  int y = int(mod(scaledCoord.y, 8.0));
  float threshold = getBayerValue(x, y) - 0.25;
  float step = 1.0 / max(colorNum - 1.0, 1.0);
  color += threshold * step;
  float bias = 0.12;
  color = clamp(color - bias, 0.0, 1.0);
  return floor(color * max(colorNum - 1.0, 1.0) + 0.5) / max(colorNum - 1.0, 1.0);
}

void main() {
  vec2 uv = gl_FragCoord.xy / resolution.xy;
  vec2 centeredUv = uv - 0.5;
  centeredUv.x *= resolution.x / resolution.y;
  float f = pattern(centeredUv);
  vec3 baseColor = vec3(0.03, 0.06, 0.14);
  vec3 col = mix(baseColor, waveColor, f);
  col = col * 1.18 + vec3(0.04, 0.05, 0.08);
  col = dither(uv, col);
  gl_FragColor = vec4(col, 1.0);
}
`;
    },
    createShader(gl, type, source) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        throw new Error(gl.getShaderInfoLog(shader) || 'shader compile failed');
      }
      return shader;
    },
    createProgram(gl, vs, fs) {
      const program = gl.createProgram();
      gl.attachShader(program, this.createShader(gl, gl.VERTEX_SHADER, vs));
      gl.attachShader(program, this.createShader(gl, gl.FRAGMENT_SHADER, fs));
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        throw new Error(gl.getProgramInfoLog(program) || 'program link failed');
      }
      return program;
    },
    initBackground() {
      this.teardownBackground();

      const canvas = document.createElement('canvas');
      canvas.style.width = '100%';
      canvas.style.height = '100%';
      canvas.style.display = 'block';
      this.$refs.bg.appendChild(canvas);
      this.bgCanvas = canvas;

      const gl = canvas.getContext('webgl', { alpha: true, antialias: false });
      if (!gl) return;
      this.bgGl = gl;

      const program = this.createProgram(
        gl,
        this.vertexShader(),
        this.fragmentShader()
      );
      this.bgProgram = program;
      gl.useProgram(program);

      const buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(
        gl.ARRAY_BUFFER,
        new Float32Array([-1, -1, 0, 0, 1, -1, 1, 0, -1, 1, 0, 1, 1, 1, 1, 1]),
        gl.STATIC_DRAW
      );

      const positionLocation = gl.getAttribLocation(program, 'position');
      const uvLocation = gl.getAttribLocation(program, 'uv');
      gl.enableVertexAttribArray(positionLocation);
      gl.enableVertexAttribArray(uvLocation);
      gl.vertexAttribPointer(positionLocation, 2, gl.FLOAT, false, 16, 0);
      gl.vertexAttribPointer(uvLocation, 2, gl.FLOAT, false, 16, 8);

      this.bgUniforms = {
        time: gl.getUniformLocation(program, 'time'),
        resolution: gl.getUniformLocation(program, 'resolution'),
        waveSpeed: gl.getUniformLocation(program, 'waveSpeed'),
        waveFrequency: gl.getUniformLocation(program, 'waveFrequency'),
        waveAmplitude: gl.getUniformLocation(program, 'waveAmplitude'),
        waveColor: gl.getUniformLocation(program, 'waveColor'),
        colorNum: gl.getUniformLocation(program, 'colorNum'),
        pixelSize: gl.getUniformLocation(program, 'pixelSize'),
      };

      const resize = () => {
        if (!this.bgGl || !this.bgUniforms || !this.$refs.bg) return;
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        const width = Math.max(
          1,
          Math.floor(this.$refs.bg.clientWidth * ratio)
        );
        const height = Math.max(
          1,
          Math.floor(this.$refs.bg.clientHeight * ratio)
        );
        canvas.width = width;
        canvas.height = height;
        this.bgGl.viewport(0, 0, width, height);
        this.bgGl.uniform2f(this.bgUniforms.resolution, width, height);
      };

      this.resizeBackground = resize;
      resize();

      const draw = time => {
        if (!this.bgGl || !this.bgUniforms) return;
        this.bgGl.uniform1f(
          this.bgUniforms.time,
          this.state.disableAnimation ? 0 : time * 0.001
        );
        this.bgGl.uniform1f(this.bgUniforms.waveSpeed, this.state.waveSpeed);
        this.bgGl.uniform1f(
          this.bgUniforms.waveFrequency,
          this.state.waveFrequency
        );
        this.bgGl.uniform1f(
          this.bgUniforms.waveAmplitude,
          this.state.waveAmplitude
        );
        this.bgGl.uniform3f(
          this.bgUniforms.waveColor,
          this.state.waveColor[0],
          this.state.waveColor[1],
          this.state.waveColor[2]
        );
        this.bgGl.uniform1f(this.bgUniforms.colorNum, this.state.colorNum);
        this.bgGl.uniform1f(this.bgUniforms.pixelSize, this.state.pixelSize);
        this.bgGl.drawArrays(this.bgGl.TRIANGLE_STRIP, 0, 4);
        this.bgRaf = requestAnimationFrame(draw);
      };

      this.bgRaf = requestAnimationFrame(draw);
    },
    teardownBackground() {
      if (this.bgRaf) {
        cancelAnimationFrame(this.bgRaf);
        this.bgRaf = 0;
      }
      if (this.bgGl) {
        this.bgGl.getExtension('WEBGL_lose_context')?.loseContext();
      }
      if (
        this.bgCanvas &&
        this.$refs.bg &&
        this.$refs.bg.contains(this.bgCanvas)
      ) {
        this.$refs.bg.removeChild(this.bgCanvas);
      }
      this.bgCanvas = null;
      this.bgGl = null;
      this.bgProgram = null;
      this.bgUniforms = null;
    },
    scheduleTilt() {
      if (!this.tiltRaf) {
        this.tiltRaf = requestAnimationFrame(this.applyTilt);
      }
    },
    applyTilt() {
      this.currentX += (this.targetX - this.currentX) * 0.12;
      this.currentY += (this.targetY - this.currentY) * 0.12;
      this.currentPullX += (this.targetPullX - this.currentPullX) * 0.16;
      this.currentPullY += (this.targetPullY - this.currentPullY) * 0.16;
      this.currentReveal += (this.targetReveal - this.currentReveal) * 0.08;

      const avatarX = -118 * this.currentReveal;
      const avatarScale = 1.08 - 0.08 * this.currentReveal;
      const copyOpacity = this.currentReveal;
      const copyX = (1 - this.currentReveal) * 24;

      const card = this.$refs.card;
      if (card) {
        card.style.setProperty('--tilt-x', `${this.currentY}deg`);
        card.style.setProperty('--tilt-y', `${this.currentX}deg`);
        card.style.setProperty('--pull-x', `${this.currentPullX}px`);
        card.style.setProperty('--pull-y', `${this.currentPullY}px`);
        card.style.setProperty('--avatar-x', `${avatarX}px`);
        card.style.setProperty('--avatar-y', `0px`);
        card.style.setProperty('--avatar-scale', `${avatarScale}`);
        card.style.setProperty('--copy-opacity', `${copyOpacity}`);
        card.style.setProperty('--copy-x', `${copyX}px`);
        card.style.setProperty('--lift', this.active ? '-4px' : '0px');
      }

      if (
        Math.abs(this.targetX - this.currentX) > 0.01 ||
        Math.abs(this.targetY - this.currentY) > 0.01 ||
        Math.abs(this.targetPullX - this.currentPullX) > 0.01 ||
        Math.abs(this.targetPullY - this.currentPullY) > 0.01 ||
        Math.abs(this.targetReveal - this.currentReveal) > 0.01
      ) {
        this.tiltRaf = requestAnimationFrame(this.applyTilt);
      } else {
        this.tiltRaf = 0;
      }
    },
    onCardEnter() {
      this.active = true;
      this.isActive = true;
      this.targetReveal = 1;
      this.scheduleTilt();
    },
    onCardMove(event) {
      const card = this.$refs.card;
      if (!card) return;
      const rect = card.getBoundingClientRect();
      const px = (event.clientX - rect.left) / rect.width;
      const py = (event.clientY - rect.top) / rect.height;
      this.targetX = this.clamp((px - 0.5) * 18, -9, 9);
      this.targetY = this.clamp((0.5 - py) * 14, -7, 7);
      this.targetPullX = this.clamp((px - 0.5) * 44, -32, 32);
      this.targetPullY = this.clamp((py - 0.5) * 36, -26, 26);
      this.scheduleTilt();
    },
    onCardLeave() {
      this.active = false;
      this.isActive = false;
      this.targetX = 0;
      this.targetY = 0;
      this.targetPullX = 0;
      this.targetPullY = 0;
      this.targetReveal = 0;
      this.scheduleTilt();
    },
  },
};
</script>

<style lang="scss" scoped>
.about-page {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: #090d18;
  opacity: 0;
  animation: aboutPageFadeIn 1s cubic-bezier(0.22, 0.9, 0.25, 1) forwards;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}

.about-page.is-leaving {
  pointer-events: none;
  animation: aboutPageFadeOut 1s cubic-bezier(0.22, 0.9, 0.25, 1) forwards;
}

@keyframes aboutPageFadeIn {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes aboutPageFadeOut {
  from {
    opacity: 1;
  }
  to {
    opacity: 0;
  }
}

.bg,
.overlay {
  position: absolute;
  inset: 0;
}

.bg {
  overflow: hidden;
  background: radial-gradient(
      circle at 50% 28%,
      rgba(131, 173, 255, 0.12),
      transparent 32%
    ),
    radial-gradient(
      circle at 50% 50%,
      rgba(76, 129, 255, 0.08),
      transparent 45%
    ),
    linear-gradient(180deg, rgba(5, 9, 18, 0.96), rgba(4, 7, 14, 1));
  transform: scale(1.03);
}

.bg::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(
      circle at 50% 40%,
      rgba(255, 255, 255, 0.08),
      transparent 26%
    ),
    radial-gradient(circle at 50% 68%, rgba(0, 0, 0, 0.18), transparent 48%),
    linear-gradient(180deg, rgba(0, 0, 0, 0.04), rgba(0, 0, 0, 0.32));
  pointer-events: none;
}

.bg canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.overlay {
  background: radial-gradient(
      circle at 20% 18%,
      rgba(104, 161, 255, 0.14),
      transparent 18%
    ),
    radial-gradient(
      circle at 82% 16%,
      rgba(155, 190, 255, 0.08),
      transparent 16%
    );
  pointer-events: none;
}

.card {
  position: relative;
  z-index: 2;
  width: min(560px, calc(100vw - 48px));
  min-height: 360px;
  margin: 0 auto;
  padding: 28px;
  top: 50%;
  transform: perspective(1100px)
    translate3d(var(--pull-x, 0px), var(--pull-y, 0px), 0)
    rotateX(var(--tilt-x, 0deg)) rotateY(var(--tilt-y, 0deg))
    translateY(calc(-50% + var(--lift, 0px)));
  border-radius: 28px;
  background: rgba(16, 20, 28, 0.52);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 30px 90px rgba(0, 0, 0, 0.45),
    inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(22px) saturate(140%);
  -webkit-backdrop-filter: blur(22px) saturate(140%);
  transform-style: preserve-3d;
  will-change: transform;
  cursor: pointer;
  outline: none;
}

.card.is-active {
  box-shadow: 0 40px 110px rgba(0, 0, 0, 0.52),
    inset 0 1px 0 rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.16);
}

.card:focus-visible {
  border-color: rgba(177, 211, 255, 0.44);
  box-shadow: 0 40px 110px rgba(0, 0, 0, 0.52),
    0 0 0 3px rgba(93, 156, 255, 0.22),
    inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.card-inner {
  position: relative;
  min-height: 304px;
  transform-style: preserve-3d;
  transition: transform 760ms cubic-bezier(0.22, 1, 0.36, 1);
  will-change: transform;
}

.card.is-flipped .card-inner {
  transform: rotateY(180deg);
}

.hero {
  display: block;
  min-height: 304px;
  position: relative;
}

.card-face {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background: transparent;
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
  transform-style: preserve-3d;
  transition: opacity 180ms ease, visibility 0s linear 180ms;
}

.card-front {
  opacity: 1;
  visibility: visible;
  background: transparent;
  transform: rotateY(0deg);
}

.card-back {
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  visibility: hidden;
  background: transparent;
  transform: rotateY(180deg);
}

.card.is-flipped .card-front {
  opacity: 0;
  visibility: hidden;
}

.card.is-flipped .card-back {
  opacity: 1;
  visibility: visible;
  transition-delay: 360ms, 360ms;
}

.logo-reveal {
  position: relative;
  width: min(100%, 340px);
  height: 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(235, 246, 255, 0.96);
  transform: translateZ(38px);
}

.logo-grid {
  position: absolute;
  inset: 12px 0;
}

.logo-shard,
.logo-line,
.logo-spark {
  position: absolute;
  display: block;
  opacity: 0;
  pointer-events: none;
}

.logo-shard {
  border: 1px solid rgba(177, 211, 255, 0.55);
  background: linear-gradient(
    135deg,
    rgba(101, 173, 255, 0.28),
    rgba(255, 255, 255, 0.04)
  );
  box-shadow: 0 0 34px rgba(89, 157, 255, 0.24),
    inset 0 1px 0 rgba(255, 255, 255, 0.12);
  animation: logoShardIn 760ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.shard-a {
  width: 74px;
  height: 118px;
  left: 8px;
  top: 42px;
  clip-path: polygon(50% 0, 100% 100%, 70% 100%, 50% 52%, 30% 100%, 0 100%);
  animation-delay: 120ms;
}

.shard-r {
  width: 82px;
  height: 116px;
  left: 88px;
  top: 40px;
  clip-path: polygon(0 0, 68% 0, 100% 28%, 78% 54%, 100% 100%, 66% 100%, 48% 62%, 30% 62%, 30% 100%, 0 100%);
  animation-delay: 210ms;
}

.shard-i {
  width: 38px;
  height: 116px;
  left: 184px;
  top: 40px;
  clip-path: polygon(10% 0, 90% 0, 90% 100%, 10% 100%);
  animation-delay: 300ms;
}

.shard-a2 {
  width: 74px;
  height: 118px;
  right: 8px;
  top: 42px;
  clip-path: polygon(50% 0, 100% 100%, 70% 100%, 50% 52%, 30% 100%, 0 100%);
  animation-delay: 390ms;
}

.logo-line {
  height: 1px;
  left: 18px;
  right: 18px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(177, 211, 255, 0.66),
    transparent
  );
  transform-origin: center;
  animation: logoLineIn 820ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.line-top {
  top: 26px;
  animation-delay: 80ms;
}

.line-bottom {
  bottom: 24px;
  animation-delay: 460ms;
}

.logo-spark {
  width: 9px;
  height: 9px;
  border-radius: 999px;
  background: rgba(202, 228, 255, 0.92);
  box-shadow: 0 0 22px rgba(101, 173, 255, 0.8);
  animation: logoSparkIn 620ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.spark-left {
  left: 0;
  top: 24px;
  animation-delay: 520ms;
}

.spark-right {
  right: 0;
  bottom: 21px;
  animation-delay: 620ms;
}

.logo-word {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: clamp(52px, 11vw, 86px);
  line-height: 1;
  font-weight: 700;
  letter-spacing: 0;
  text-shadow: 0 0 26px rgba(101, 173, 255, 0.38);
}

.logo-word span {
  opacity: 0;
  transform: translateY(18px) scale(0.94);
  animation: logoLetterIn 640ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.logo-word span:nth-child(1) {
  animation-delay: 560ms;
}

.logo-word span:nth-child(2) {
  animation-delay: 640ms;
}

.logo-word span:nth-child(3) {
  animation-delay: 720ms;
}

.logo-word span:nth-child(4) {
  animation-delay: 800ms;
}

.avatar-wrap {
  width: 132px;
  height: 132px;
  border-radius: 50%;
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate3d(
      calc(-50% + var(--avatar-x, 0px)),
      calc(-50% + var(--avatar-y, 0px)),
      0
    )
    scale(var(--avatar-scale, 1.08));
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.18);
  box-shadow: 0 18px 36px rgba(0, 0, 0, 0.32),
    inset 0 1px 0 rgba(255, 255, 255, 0.08);
  will-change: transform;
}

.avatar {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center center;
  display: block;
}

.copy {
  display: flex;
  flex-direction: column;
  gap: 10px;
  color: var(--text);
  position: absolute;
  left: calc(50% + 72px);
  top: 50%;
  opacity: var(--copy-opacity, 0);
  transform: translate3d(calc(var(--copy-x, 0px)), -50%, 0);
  pointer-events: none;
  will-change: transform, opacity;
}

.eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: var(--muted);
}

h1 {
  margin: 0;
  font-size: 42px;
  line-height: 1;
  letter-spacing: -0.03em;
}

.id {
  margin: 0;
  font-size: 18px;
  color: var(--muted);
}

@keyframes logoShardIn {
  from {
    opacity: 0;
    transform: translate3d(0, 18px, 0) rotateX(42deg) scale(0.82);
    filter: blur(8px);
  }
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) rotateX(0deg) scale(1);
    filter: blur(0);
  }
}

@keyframes logoLineIn {
  from {
    opacity: 0;
    transform: scaleX(0);
  }
  to {
    opacity: 1;
    transform: scaleX(1);
  }
}

@keyframes logoSparkIn {
  from {
    opacity: 0;
    transform: scale(0);
  }
  60% {
    opacity: 1;
    transform: scale(1.4);
  }
  to {
    opacity: 0.85;
    transform: scale(1);
  }
}

@keyframes logoLetterIn {
  from {
    opacity: 0;
    transform: translateY(18px) scale(0.94);
    filter: blur(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
    filter: blur(0);
  }
}

@media (max-width: 720px) {
  .card {
    min-height: 420px;
    padding: 22px;
    border-radius: 24px;
  }
  .hero {
    text-align: center;
  }
  .card-inner {
    min-height: 376px;
  }
  .logo-reveal {
    height: 292px;
  }
  .logo-grid {
    inset: 48px 0;
    transform: scale(0.86);
  }
  .copy {
    left: 50%;
    top: calc(50% + 92px);
    transform: translate3d(calc(-50% + var(--copy-x, 0px)), 0, 0);
    align-items: center;
  }
  h1 {
    font-size: 36px;
  }
}
</style>
