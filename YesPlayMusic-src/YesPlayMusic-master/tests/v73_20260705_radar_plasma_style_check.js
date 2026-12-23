const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const effect = read('src/components/RadarBackgroundEffect.vue');
const playlist = read('src/views/playlist.vue');

assert(
  effect.includes('const PLASMA_FRAGMENT = `') &&
    effect.includes('vec3 plasmaGreen = vec3(0.6196, 0.9490, 0.7451);') &&
    effect.includes("'radar-style-plasma': PLASMA_FRAGMENT"),
  'RadarBackgroundEffect must expose the Plasma shader variant'
);

assert(
  playlist.includes("'radar-style-plasma'") &&
    playlist.includes("{ value: 'radar-style-plasma', label: 'Plasma' }"),
  'playlist radar menu and random pool must include Plasma'
);

console.log('Radar Plasma style contract check passed.');
