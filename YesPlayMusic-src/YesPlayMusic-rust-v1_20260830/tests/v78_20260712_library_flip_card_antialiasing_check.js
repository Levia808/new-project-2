const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const library = fs.readFileSync(
  path.join(root, 'src', 'views', 'library.vue'),
  'utf8'
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  library.includes('clip-path: inset(0 round 8px);') &&
    library.includes('-webkit-backface-visibility: hidden;') &&
    library.includes('outline: 1px solid transparent;') &&
    library.includes('will-change: transform;'),
  'Flip card faces must keep compositor-friendly edge antialiasing styles'
);

assert(
  library.includes('-webkit-font-smoothing: antialiased;') &&
    library.includes('text-rendering: geometricPrecision;'),
  'Flip card back text must keep font antialiasing styles'
);

assert(
  library.includes('&::before') &&
    library.includes('inset 0 0 0 0.5px rgba(255, 253, 247, 0.42)') &&
    library.includes('transform: translateZ(0.4px);'),
  'Flip card back border must use a subpixel overlay instead of a transformed border'
);

console.log('Library flip card antialiasing check passed.');
