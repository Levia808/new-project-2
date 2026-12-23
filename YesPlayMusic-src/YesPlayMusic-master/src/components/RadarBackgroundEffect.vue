<template>
  <div ref="container" class="radar-background-effect" aria-hidden="true"></div>
</template>

<script>
const VERTEX_SHADER = `
attribute vec2 aPosition;
varying vec2 vUv;

void main() {
  vUv = aPosition * 0.5 + 0.5;
  gl_Position = vec4(aPosition, 0.0, 1.0);
}
`;

const PLASMA_VERTEX_SHADER = `#version 300 es
precision highp float;
in vec2 position;
in vec2 uv;
out vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position, 0.0, 1.0);
}
`;

const DITHER_VERTEX_SHADER = `
attribute vec2 position;
attribute vec2 uv;
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position, 0.0, 1.0);
}
`;

const DITHER_FRAGMENT = `
precision highp float;

uniform float time;
uniform vec2 resolution;
uniform float waveSpeed;
uniform float waveFrequency;
uniform float waveAmplitude;
uniform vec3 waveColor;
uniform vec2 mousePos;
uniform int enableMouseInteraction;
uniform float mouseRadius;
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
  float step = 1.0 / (colorNum - 1.0);
  color += threshold * step;
  float bias = 0.2;
  color = clamp(color - bias, 0.0, 1.0);
  return floor(color * (colorNum - 1.0) + 0.5) / (colorNum - 1.0);
}

void main() {
  vec2 uv = gl_FragCoord.xy / resolution.xy;
  vec2 centeredUv = uv - 0.5;
  centeredUv.x *= resolution.x / resolution.y;
  
  float f = pattern(centeredUv);
  
  if (enableMouseInteraction == 1) {
    vec2 mouseNDC = (mousePos / resolution - 0.5) * vec2(1.0, -1.0);
    mouseNDC.x *= resolution.x / resolution.y;
    float dist = length(centeredUv - mouseNDC);
    float effect = 1.0 - smoothstep(0.0, mouseRadius, dist);
    f -= 0.5 * effect;
  }
  
  vec3 col = mix(vec3(0.0), waveColor, f);
  col = dither(uv, col);
  
  gl_FragColor = vec4(col, 1.0);
}
`;

const TERMINAL_FRAGMENT = `
precision highp float;

uniform float uTime;
uniform vec2 uResolution;
uniform vec2 uMouse;
varying vec2 vUv;

float time;

float hash21(vec2 p) {
  p = fract(p * 234.56);
  p += dot(p, p + 34.56);
  return fract(p.x * p.y);
}

float noise(vec2 p) {
  return sin(p.x * 10.0) * sin(p.y * (3.0 + sin(time * 0.090909))) + 0.2;
}

mat2 rotate(float angle) {
  float c = cos(angle);
  float s = sin(angle);
  return mat2(c, -s, s, c);
}

float fbm(vec2 p) {
  p *= 1.1;
  float f = 0.0;
  float amp = 0.64;
  mat2 modify0 = rotate(time * 0.02);
  f += amp * noise(p);
  p = modify0 * p * 2.0;
  amp *= 0.454545;
  mat2 modify1 = rotate(time * 0.02);
  f += amp * noise(p);
  p = modify1 * p * 2.0;
  amp *= 0.454545;
  mat2 modify2 = rotate(time * 0.08);
  f += amp * noise(p);
  return f;
}

float pattern(vec2 p, out vec2 q, out vec2 r) {
  vec2 offset1 = vec2(1.0);
  vec2 offset0 = vec2(0.0);
  mat2 rot01 = rotate(0.1 * time);
  mat2 rot1 = rotate(0.1);
  q = vec2(fbm(p + offset1), fbm(rot01 * p + offset1));
  r = vec2(fbm(rot1 * q + offset0), fbm(q + offset0));
  return fbm(p + r);
}

float digit(vec2 p) {
  vec2 grid = vec2(30.0, 15.0);
  vec2 s = floor(p * grid) / grid;
  p = p * grid;
  vec2 q;
  vec2 r;
  float intensity = pattern(s * 0.1, q, r) * 1.3 - 0.03;

  vec2 mouseWorld = vec2(uMouse.x / uResolution.x, 1.0 - uMouse.y / uResolution.y);
  float distToMouse = distance(s, mouseWorld);
  float mouseInfluence = exp(-distToMouse * 8.0) * 1.4;
  intensity += mouseInfluence;
  intensity += sin(distToMouse * 20.0 - uTime * 5.0) * 0.1 * mouseInfluence;

  p = fract(p);
  p *= 1.5;

  float px5 = p.x * 5.0;
  float py5 = (1.0 - p.y) * 5.0;
  float x = fract(px5);
  float y = fract(py5);
  float i = floor(py5) - 2.0;
  float j = floor(px5) - 2.0;
  float f = (i * i + j * j) * 0.0625;
  float isOn = step(0.1, intensity - f);
  float brightness = isOn * (0.2 + y * 0.8) * (0.75 + x * 0.25);

  return step(0.0, p.x) * step(p.x, 1.0) * step(0.0, p.y) * step(p.y, 1.0) * brightness;
}

float onOff(float a, float b, float c) {
  return step(c, sin(uTime + a * cos(uTime * b)));
}

float displace(vec2 look) {
  float y = look.y - mod(uTime * 0.25, 1.0);
  float window = 1.0 / (1.0 + 50.0 * y * y);
  return sin(look.y * 20.0 + uTime) * 0.0125 * onOff(4.0, 2.0, 0.8) * (1.0 + cos(uTime * 60.0)) * window;
}

vec3 getColor(vec2 p) {
  float bar = step(mod(p.y + time * 20.0, 1.0), 0.2) * 0.4 + 1.0;
  bar *= 0.42;

  float displacement = displace(p);
  p.x += displacement * 1.36;
  float middle = digit(p);

  const float off = 0.002;
  float sum =
    digit(p + vec2(-off, -off)) + digit(p + vec2(0.0, -off)) + digit(p + vec2(off, -off)) +
    digit(p + vec2(-off, 0.0)) + digit(p + vec2(0.0, 0.0)) + digit(p + vec2(off, 0.0)) +
    digit(p + vec2(-off, off)) + digit(p + vec2(0.0, off)) + digit(p + vec2(off, off));

  return vec3(0.9) * middle + sum * 0.1 * vec3(1.0) * bar;
}

void main() {
  time = uTime * 0.333333;
  vec2 uv = vUv;
  vec2 c = uv * 2.0 - 1.0;
  float r2 = dot(c, c);
  uv = c * (1.0 + 0.16 * r2) * 0.5 + 0.5;

  vec2 p = uv;
  p.x *= uResolution.x / uResolution.y;
  vec3 col = getColor(p);
  vec2 ca = vec2(1.4) / uResolution.xy;
  col.r = getColor(p + ca).r;
  col.b = getColor(p - ca).b;
  col *= vec3(0.54, 1.0, 0.82);
  col *= 1.25;
  col += (hash21(gl_FragCoord.xy) - 0.5) * 0.035;

  gl_FragColor = vec4(col, 0.92);
}
`;

const AURORA_FRAGMENT = `
precision highp float;

uniform float uTime;
uniform vec2 uResolution;
varying vec2 vUv;

vec3 permute(vec3 x) {
  return mod(((x * 34.0) + 1.0) * x, 289.0);
}

float snoise(vec2 v) {
  const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
  vec2 i = floor(v + dot(v, C.yy));
  vec2 x0 = v - i + dot(i, C.xx);
  vec2 i1 = x0.x > x0.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
  vec4 x12 = x0.xyxy + C.xxzz;
  x12.xy -= i1;
  i = mod(i, 289.0);
  vec3 p = permute(permute(i.y + vec3(0.0, i1.y, 1.0)) + i.x + vec3(0.0, i1.x, 1.0));
  vec3 m = max(0.5 - vec3(dot(x0, x0), dot(x12.xy, x12.xy), dot(x12.zw, x12.zw)), 0.0);
  m = m * m;
  m = m * m;
  vec3 x = 2.0 * fract(p * C.www) - 1.0;
  vec3 h = abs(x) - 0.5;
  vec3 ox = floor(x + 0.5);
  vec3 a0 = x - ox;
  m *= 1.79284291400159 - 0.85373472095314 * (a0 * a0 + h * h);
  vec3 g;
  g.x = a0.x * x0.x + h.x * x0.y;
  g.yz = a0.yz * x12.xz + h.yz * x12.yw;
  return 130.0 * dot(m, g);
}

vec3 colorRamp(float factor) {
  vec3 a = vec3(0.02, 0.09, 0.08);
  vec3 b = vec3(0.49, 1.0, 0.40);
  vec3 c = vec3(0.0, 0.79, 1.0);
  return factor < 0.5 ? mix(a, b, factor * 2.0) : mix(b, c, (factor - 0.5) * 2.0);
}

void main() {
  vec2 uv = gl_FragCoord.xy / uResolution.xy;
  vec3 rampColor = colorRamp(uv.x);

  float height = snoise(vec2(uv.x * 2.0 + uTime * 0.1, uTime * 0.25)) * 0.55;
  height = exp(height);
  height = uv.y * 2.0 - height + 0.24;

  float intensity = 0.6 * height;
  float alpha = smoothstep(-0.04, 0.46, intensity);
  vec3 auroraColor = intensity * rampColor;

  vec2 glowUv = uv - vec2(0.5, 0.18);
  float glow = 1.0 - smoothstep(0.0, 0.82, length(glowUv * vec2(0.8, 1.7)));
  auroraColor += vec3(0.02, 0.16, 0.15) + glow * vec3(0.03, 0.22, 0.18);

  gl_FragColor = vec4(auroraColor, clamp(alpha * 0.86 + glow * 0.24, 0.2, 0.94));
}
`;

const PIXEL_SNOW_VERTEX_SHADER = `#version 300 es
precision highp float;
in vec3 position;
void main() {
  gl_Position = vec4(position, 1.0);
}
`;

const PIXEL_SNOW_FRAGMENT = `#version 300 es
precision highp float;
out vec4 fragColor;

uniform float uTime;
uniform vec2 uResolution;
uniform float uFlakeSize;
uniform float uMinFlakeSize;
uniform float uPixelResolution;
uniform float uSpeed;
uniform float uDepthFade;
uniform float uFarPlane;
uniform vec3 uColor;
uniform float uBrightness;
uniform float uGamma;
uniform float uDensity;
uniform float uVariant;
uniform float uDirection;

#define M1 1597334677U
#define M2 3812015801U
#define M3 3299493293U
#define F0 (1.0/float(0xffffffffU))
#define hash(n) n*(n^(n>>15))
#define coord3(p) (uvec3(p).x*M1^uvec3(p).y*M2^uvec3(p).z*M3)

vec3 hash3(uint n) {
  return vec3(hash(n) * uvec3(0x1U, 0x1ffU, 0x3ffffU)) * F0;
}

float snowflakeDist(vec2 p) {
  float r = length(p);
  float a = atan(p.y, p.x);
  float PI = 3.14159265;
  a = abs(mod(a + PI / 6.0, PI / 3.0) - PI / 6.0);
  vec2 q = r * vec2(cos(a), sin(a));
  float dMain = abs(q.y);
  dMain = max(dMain, max(-q.x, q.x - 1.0));
  vec2 b1s = vec2(0.4, 0.0);
  vec2 b1d = vec2(0.574, 0.819);
  float b1t = clamp(dot(q - b1s, b1d), 0.0, 0.4);
  float dB1 = length(q - b1s - b1t * b1d);
  vec2 b2s = vec2(0.7, 0.0);
  float b2t = clamp(dot(q - b2s, b1d), 0.0, 0.25);
  float dB2 = length(q - b2s - b2t * b1d);
  return min(dMain, min(dB1, dB2)) * 10.0;
}

void main() {
  float pixelSize = max(1.0, floor(0.5 + uResolution.x / uPixelResolution));
  vec2 fragCoord = floor(gl_FragCoord.xy / pixelSize);
  vec2 res = uResolution / pixelSize;

  vec3 ray = normalize(vec3((fragCoord - res * 0.5) / res.x, 1.0));

  vec3 camK = normalize(vec3(1.0, 1.0, 1.0));
  vec3 camI = normalize(vec3(1.0, 0.0, -1.0));
  vec3 camJ = cross(camK, camI);
  ray = ray.x * camI + ray.y * camJ + ray.z * camK;

  float windX = cos(uDirection) * 0.4;
  float windY = sin(uDirection) * 0.4;
  vec3 camPos = (windX * camI + windY * camJ + 0.1 * camK) * uTime * uSpeed;
  vec3 pos = camPos;

  vec3 strides = 1.0 / max(abs(ray), vec3(0.001));
  vec3 phase = fract(pos) * strides;
  phase = mix(strides - phase, phase, step(ray, vec3(0.0)));

  float t = 0.0;
  for (int i = 0; i < 256; i++) {
    if (t >= uFarPlane) break;
    vec3 fpos = floor(pos);
    float cellHash = hash3(coord3(fpos)).x;

    if (cellHash < uDensity) {
      vec3 h = hash3(coord3(fpos));
      vec3 flakePos = 0.5 - 0.5 * cos(
        4.0 * sin(fpos.yzx * 0.073) +
        4.0 * sin(fpos.zxy * 0.27) +
        2.0 * h +
        uTime * uSpeed * 0.1 * vec3(7.0, 8.0, 5.0)
      );
      flakePos = flakePos * 0.8 + 0.1 + fpos;

      float toIntersection = dot(flakePos - pos, camK) / dot(ray, camK);
      if (toIntersection > 0.0) {
        vec3 testPos = pos + ray * toIntersection - flakePos;
        vec2 testUV = abs(vec2(dot(testPos, camI), dot(testPos, camJ)));
        float depth = dot(flakePos - camPos, camK);
        float flakeSize = max(uFlakeSize, uMinFlakeSize * depth * 0.5 / res.x);
        float dist;
        if (uVariant < 0.5) dist = max(testUV.x, testUV.y);
        else if (uVariant < 1.5) dist = length(testUV);
        else dist = snowflakeDist(vec2(dot(testPos, camI), dot(testPos, camJ)) / flakeSize) * flakeSize;

        if (dist < flakeSize) {
          float intensity = exp2(-(t + toIntersection) / uDepthFade) *
                           min(1.0, pow(uFlakeSize / flakeSize, 2.0)) * uBrightness;
          fragColor = vec4(uColor * pow(vec3(intensity), vec3(uGamma)), 1.0);
          return;
        }
      }
    }

    float nextStep = min(min(phase.x, phase.y), phase.z);
    vec3 sel = step(phase, vec3(nextStep));
    phase = phase - nextStep + strides * sel;
    t += nextStep;
    pos = mix(pos + ray * nextStep, floor(pos + ray * nextStep + 0.5), sel);
  }

  fragColor = vec4(0.0);
}
`;

const PLASMA_FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 iResolution;
uniform float iTime;
uniform vec3 uCustomColor;
uniform float uUseCustomColor;
uniform float uSpeed;
uniform float uDirection;
uniform float uScale;
uniform float uOpacity;
uniform vec2 uMouse;
uniform float uMouseInteractive;
out vec4 fragColor;

void mainImage(out vec4 o, vec2 C) {
  vec2 center = iResolution.xy * 0.5;
  C = (C - center) / uScale + center;
  
  vec2 mouseOffset = (uMouse - center) * 0.0002;
  C += mouseOffset * length(C - center) * step(0.5, uMouseInteractive);
  
  float i, d, z, T = iTime * uSpeed * uDirection;
  vec3 O, p, S;

  for (vec2 r = iResolution.xy, Q; ++i < 60.; O += o.w/d*o.xyz) {
    p = z*normalize(vec3(C-.5*r,r.y)); 
    p.z -= 4.; 
    S = p;
    d = p.y-T;
    
    p.x += .4*(1.+p.y)*sin(d + p.x*0.1)*cos(.34*d + p.x*0.05); 
    Q = p.xz *= mat2(cos(p.y+vec4(0,11,33,0)-T)); 
    z+= d = abs(sqrt(length(Q*Q)) - .25*(5.+S.y))/3.+8e-4; 
    o = 1.+sin(S.y+p.z*.5+S.z-length(S-p)+vec4(2,1,0,8));
  }
  
  o.xyz = tanh(O/1e4);
}

bool finite1(float x){ return !(isnan(x) || isinf(x)); }
vec3 sanitize(vec3 c){
  return vec3(
    finite1(c.r) ? c.r : 0.0,
    finite1(c.g) ? c.g : 0.0,
    finite1(c.b) ? c.b : 0.0
  );
}

void main() {
  vec4 o = vec4(0.0);
  mainImage(o, gl_FragCoord.xy);
  vec3 rgb = sanitize(o.rgb);
  
  float intensity = (rgb.r + rgb.g + rgb.b) / 3.0;
  vec3 customColor = intensity * uCustomColor;
  vec3 finalColor = mix(rgb, customColor, step(0.5, uUseCustomColor));
  
  float alpha = length(rgb) * uOpacity;
  fragColor = vec4(finalColor, alpha);
}`;

const FRAGMENTS = {
  'radar-style-dither': DITHER_FRAGMENT,
  'radar-style-terminal': TERMINAL_FRAGMENT,
  'radar-style-aurora': AURORA_FRAGMENT,
  'radar-style-pixelsnow': PIXEL_SNOW_FRAGMENT,
  'radar-style-plasma': PLASMA_FRAGMENT,
};

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);

  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const message = gl.getShaderInfoLog(shader);
    gl.deleteShader(shader);
    throw new Error(message);
  }

  return shader;
}

function createProgram(gl, fragment) {
  const vertex =
    fragment === PLASMA_FRAGMENT
      ? PLASMA_VERTEX_SHADER
      : fragment === DITHER_FRAGMENT
        ? DITHER_VERTEX_SHADER
        : fragment === PIXEL_SNOW_FRAGMENT
          ? PIXEL_SNOW_VERTEX_SHADER
        : VERTEX_SHADER;
  const vertexShader = compileShader(gl, gl.VERTEX_SHADER, vertex);
  const fragmentShader = compileShader(gl, gl.FRAGMENT_SHADER, fragment);
  const program = gl.createProgram();

  gl.attachShader(program, vertexShader);
  gl.attachShader(program, fragmentShader);
  gl.linkProgram(program);
  gl.deleteShader(vertexShader);
  gl.deleteShader(fragmentShader);

  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    const message = gl.getProgramInfoLog(program);
    gl.deleteProgram(program);
    throw new Error(message);
  }

  return program;
}

export default {
  name: 'RadarBackgroundEffect',
  props: {
    variant: {
      type: String,
      default: 'radar-style-aurora',
    },
  },
  data() {
    return {
      animationFrame: 0,
      gl: null,
      program: null,
      buffer: null,
      resizeObserver: null,
      uniformLocations: {},
      startTime: 0,
      targetMouse: [0.5, 0.5],
      smoothMouse: [0.5, 0.5],
    };
  },
  watch: {
    variant() {
      this.reset();
      this.$nextTick(this.setup);
    },
  },
  mounted() {
    document.addEventListener('visibilitychange', this.syncAnimation);
    this.setup();
  },
  beforeDestroy() {
    document.removeEventListener('visibilitychange', this.syncAnimation);
    this.reset();
  },
  methods: {
    syncAnimation() {
      if (document.hidden) {
        cancelAnimationFrame(this.animationFrame);
        this.animationFrame = 0;
      } else if (!this.animationFrame) {
        this.render();
      }
    },
    setup() {
      const container = this.$refs.container;
      if (!container) return;

      const canvas = document.createElement('canvas');
      const gl = canvas.getContext(
        this.variant === 'radar-style-plasma' ||
          this.variant === 'radar-style-pixelsnow'
          ? 'webgl2'
          : 'webgl',
        {
        alpha: true,
        antialias: false,
        premultipliedAlpha: false,
        powerPreference: 'high-performance',
        }
      );

      if (!gl) return;

      try {
        const fragment = FRAGMENTS[this.variant] || AURORA_FRAGMENT;
        const program = createProgram(gl, fragment);
        const buffer = gl.createBuffer();

        this.gl = gl;
        this.program = program;
        this.buffer = buffer;
        this.startTime = performance.now();
        this.targetMouse =
          this.variant === 'radar-style-plasma' ||
          this.variant === 'radar-style-dither'
            ? [0, 0]
            : [0.5, 0.5];
        this.smoothMouse =
          this.variant === 'radar-style-dither' ? [0, 0] : [0.5, 0.5];
        this.uniformLocations = {
          uTime: gl.getUniformLocation(program, 'uTime'),
          uResolution: gl.getUniformLocation(program, 'uResolution'),
          uMouse: gl.getUniformLocation(program, 'uMouse'),
          time: gl.getUniformLocation(program, 'time'),
          resolution: gl.getUniformLocation(program, 'resolution'),
          mousePos: gl.getUniformLocation(program, 'mousePos'),
          waveSpeed: gl.getUniformLocation(program, 'waveSpeed'),
          waveFrequency: gl.getUniformLocation(program, 'waveFrequency'),
          waveAmplitude: gl.getUniformLocation(program, 'waveAmplitude'),
          waveColor: gl.getUniformLocation(program, 'waveColor'),
          enableMouseInteraction: gl.getUniformLocation(
            program,
            'enableMouseInteraction'
          ),
          mouseRadius: gl.getUniformLocation(program, 'mouseRadius'),
          colorNum: gl.getUniformLocation(program, 'colorNum'),
          pixelSize: gl.getUniformLocation(program, 'pixelSize'),
          uFlakeSize: gl.getUniformLocation(program, 'uFlakeSize'),
          uMinFlakeSize: gl.getUniformLocation(program, 'uMinFlakeSize'),
          uPixelResolution: gl.getUniformLocation(program, 'uPixelResolution'),
          uDepthFade: gl.getUniformLocation(program, 'uDepthFade'),
          uFarPlane: gl.getUniformLocation(program, 'uFarPlane'),
          uColor: gl.getUniformLocation(program, 'uColor'),
          uBrightness: gl.getUniformLocation(program, 'uBrightness'),
          uGamma: gl.getUniformLocation(program, 'uGamma'),
          uDensity: gl.getUniformLocation(program, 'uDensity'),
          uVariant: gl.getUniformLocation(program, 'uVariant'),
          uCustomColor: gl.getUniformLocation(program, 'uCustomColor'),
          uUseCustomColor: gl.getUniformLocation(program, 'uUseCustomColor'),
          uSpeed: gl.getUniformLocation(program, 'uSpeed'),
          uDirection: gl.getUniformLocation(program, 'uDirection'),
          uScale: gl.getUniformLocation(program, 'uScale'),
          uOpacity: gl.getUniformLocation(program, 'uOpacity'),
          uMouseInteractive: gl.getUniformLocation(program, 'uMouseInteractive'),
        };

        canvas.className = 'radar-background-effect-canvas';
        container.appendChild(canvas);

        gl.useProgram(program);
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        gl.bufferData(
          gl.ARRAY_BUFFER,
          new Float32Array([-1, -1, 3, -1, -1, 3]),
          gl.STATIC_DRAW
        );

        const position = gl.getAttribLocation(
          program,
          this.variant === 'radar-style-plasma' ||
            this.variant === 'radar-style-dither' ||
            this.variant === 'radar-style-pixelsnow'
            ? 'position'
            : 'aPosition'
        );
        if (position >= 0) {
          gl.enableVertexAttribArray(position);
          gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
        }
        gl.clearColor(0, 0, 0, 0);

        container.addEventListener('mousemove', this.handleMouseMove);
        container.addEventListener('mouseleave', this.handleMouseLeave);

        if (window.ResizeObserver) {
          this.resizeObserver = new ResizeObserver(this.resize);
          this.resizeObserver.observe(container);
        } else {
          window.addEventListener('resize', this.resize);
        }

        this.resize();
        this.render();
      } catch (error) {
        console.warn('[RadarBackgroundEffect]', error);
        this.reset();
      }
    },
    resize() {
      const container = this.$refs.container;
      const gl = this.gl;
      if (!container || !gl) return;

      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const width = Math.max(1, Math.floor(container.clientWidth * dpr));
      const height = Math.max(1, Math.floor(container.clientHeight * dpr));

      if (gl.canvas.width !== width || gl.canvas.height !== height) {
        gl.canvas.width = width;
        gl.canvas.height = height;
      }

      gl.viewport(0, 0, width, height);
    },
    handleMouseMove(event) {
      const container = this.$refs.container;
      if (!container) return;

      const rect = container.getBoundingClientRect();
      if (this.variant === 'radar-style-dither') {
        const normalizedX = (event.clientX - rect.left) / Math.max(rect.width, 1);
        const normalizedY = (event.clientY - rect.top) / Math.max(rect.height, 1);
        this.targetMouse = [
          normalizedX * this.gl.canvas.width,
          normalizedY * this.gl.canvas.height,
        ];
        return;
      }
      if (this.variant === 'radar-style-plasma') {
        this.targetMouse = [event.clientX - rect.left, event.clientY - rect.top];
        return;
      }

      this.targetMouse = [
        (event.clientX - rect.left) / Math.max(rect.width, 1),
        (event.clientY - rect.top) / Math.max(rect.height, 1),
      ];
    },
    handleMouseLeave() {
      if (this.variant === 'radar-style-dither') {
        const gl = this.gl;
        if (gl) this.targetMouse = [gl.canvas.width / 2, gl.canvas.height / 2];
        return;
      }
      if (this.variant === 'radar-style-plasma') return;
      this.targetMouse = [0.5, 0.5];
    },
    render() {
      const gl = this.gl;
      const program = this.program;
      if (!gl || !program || document.hidden) { this.animationFrame = 0; return; }

      this.animationFrame = requestAnimationFrame(this.render);
      if (this.variant === 'radar-style-dither') {
        this.smoothMouse[0] += (this.targetMouse[0] - this.smoothMouse[0]) * 0.05;
        this.smoothMouse[1] += (this.targetMouse[1] - this.smoothMouse[1]) * 0.05;
      } else if (this.variant !== 'radar-style-plasma') {
        this.smoothMouse[0] +=
          (this.targetMouse[0] - this.smoothMouse[0]) * 0.08;
        this.smoothMouse[1] +=
          (this.targetMouse[1] - this.smoothMouse[1]) * 0.08;
      }

      gl.useProgram(program);
      gl.uniform1f(
        this.uniformLocations.uTime,
        (performance.now() - this.startTime) * 0.001
      );
      gl.uniform2f(
        this.uniformLocations.uResolution,
        gl.canvas.width,
        gl.canvas.height
      );
      if (this.uniformLocations.uMouse) {
        const mouse =
          this.variant === 'radar-style-plasma'
            ? this.targetMouse
            : [
                this.smoothMouse[0] * gl.canvas.width,
                this.smoothMouse[1] * gl.canvas.height,
              ];
        gl.uniform2f(
          this.uniformLocations.uMouse,
          mouse[0],
          mouse[1]
        );
      }
      if (this.uniformLocations.time) {
        gl.uniform1f(this.uniformLocations.time, (performance.now() - this.startTime) * 0.001);
      }
      if (this.uniformLocations.resolution) {
        gl.uniform2f(this.uniformLocations.resolution, gl.canvas.width, gl.canvas.height);
      }
      if (this.uniformLocations.mousePos) {
        gl.uniform2f(
          this.uniformLocations.mousePos,
          this.smoothMouse[0],
          this.smoothMouse[1]
        );
      }
      if (this.uniformLocations.waveSpeed) {
        gl.uniform1f(this.uniformLocations.waveSpeed, 0.075);
      }
      if (this.uniformLocations.waveFrequency) {
        gl.uniform1f(this.uniformLocations.waveFrequency, 2.8);
      }
      if (this.uniformLocations.waveAmplitude) {
        gl.uniform1f(this.uniformLocations.waveAmplitude, 0.37);
      }
      if (this.uniformLocations.waveColor) {
        gl.uniform3f(
          this.uniformLocations.waveColor,
          0.1843137254901961,
          0.5058823529411764,
          0.9686274509803922
        );
      }
      if (this.uniformLocations.enableMouseInteraction) {
        gl.uniform1i(this.uniformLocations.enableMouseInteraction, 0);
      }
      if (this.uniformLocations.mouseRadius) {
        gl.uniform1f(this.uniformLocations.mouseRadius, -1.35);
      }
      if (this.uniformLocations.colorNum) {
        gl.uniform1f(this.uniformLocations.colorNum, 5);
      }
      if (this.uniformLocations.pixelSize) {
        gl.uniform1f(this.uniformLocations.pixelSize, 3);
      }
      if (this.uniformLocations.uFlakeSize) {
        gl.uniform1f(this.uniformLocations.uFlakeSize, 0.016);
      }
      if (this.uniformLocations.uMinFlakeSize) {
        gl.uniform1f(this.uniformLocations.uMinFlakeSize, 1.25);
      }
      if (this.uniformLocations.uPixelResolution) {
        gl.uniform1f(this.uniformLocations.uPixelResolution, 200);
      }
      if (this.uniformLocations.uSpeed) {
        gl.uniform1f(
          this.uniformLocations.uSpeed,
          this.variant === 'radar-style-pixelsnow' ? 1.8 : 0.4
        );
      }
      if (this.uniformLocations.uDepthFade) {
        gl.uniform1f(this.uniformLocations.uDepthFade, 9.5);
      }
      if (this.uniformLocations.uFarPlane) {
        gl.uniform1f(this.uniformLocations.uFarPlane, 20);
      }
      if (this.uniformLocations.uColor) {
        gl.uniform3f(this.uniformLocations.uColor, 1, 1, 1);
      }
      if (this.uniformLocations.uBrightness) {
        gl.uniform1f(this.uniformLocations.uBrightness, 0.5);
      }
      if (this.uniformLocations.uGamma) {
        gl.uniform1f(this.uniformLocations.uGamma, 0.4545);
      }
      if (this.uniformLocations.uDensity) {
        gl.uniform1f(this.uniformLocations.uDensity, 0.7);
      }
      if (this.uniformLocations.uVariant) {
        gl.uniform1f(this.uniformLocations.uVariant, 0);
      }
      if (this.uniformLocations.uDirection) {
        gl.uniform1f(
          this.uniformLocations.uDirection,
          this.variant === 'radar-style-pixelsnow'
            ? (150 * Math.PI) / 180
            : 1.0
        );
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uCustomColor
      ) {
        gl.uniform3f(
          this.uniformLocations.uCustomColor,
          0.6196078431372549,
          0.9490196078431372,
          0.7450980392156863
        );
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uUseCustomColor
      ) {
        gl.uniform1f(this.uniformLocations.uUseCustomColor, 1.0);
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uSpeed
      ) {
        gl.uniform1f(this.uniformLocations.uSpeed, 0.4);
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uDirection
      ) {
        gl.uniform1f(this.uniformLocations.uDirection, 1.0);
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uScale
      ) {
        gl.uniform1f(this.uniformLocations.uScale, 1.0);
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uOpacity
      ) {
        gl.uniform1f(this.uniformLocations.uOpacity, 1.0);
      }
      if (
        this.variant === 'radar-style-plasma' &&
        this.uniformLocations.uMouseInteractive
      ) {
        gl.uniform1f(this.uniformLocations.uMouseInteractive, 1.0);
      }

      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    reset() {
      cancelAnimationFrame(this.animationFrame);
      this.animationFrame = 0;

      const container = this.$refs.container;
      if (container) {
        container.removeEventListener('mousemove', this.handleMouseMove);
        container.removeEventListener('mouseleave', this.handleMouseLeave);
      }

      if (this.resizeObserver) {
        this.resizeObserver.disconnect();
        this.resizeObserver = null;
      } else {
        window.removeEventListener('resize', this.resize);
      }

      if (this.gl) {
        const canvas = this.gl.canvas;
        if (container && canvas.parentElement === container) {
          container.removeChild(canvas);
        }
        if (this.buffer) this.gl.deleteBuffer(this.buffer);
        if (this.program) this.gl.deleteProgram(this.program);
        const loseContext = this.gl.getExtension('WEBGL_lose_context');
        if (loseContext) loseContext.loseContext();
      }

      this.gl = null;
      this.program = null;
      this.buffer = null;
      this.uniformLocations = {};
      this.targetMouse = [0.5, 0.5];
      this.smoothMouse = [0.5, 0.5];
    },
  },
};
</script>

<style lang="scss" scoped>
.radar-background-effect {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.radar-background-effect-canvas {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
