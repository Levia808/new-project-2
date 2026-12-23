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
  library.includes('const index = center + slot;') &&
    library.includes('if (index < 0 || index >= total) continue;') &&
    !library.includes('((center + slot) % total + total) % total'),
  'Visible Cover Flow cards must be taken from the real linear list instead of wrapping around with modulo'
);

assert(
  /normalizePosition\(value\)\s*{[\s\S]*return clamp\(value, 0, total - 1\);[\s\S]*}/.test(
    library
  ) &&
    !library.includes('return ((value % total) + total) % total;'),
  'Cover Flow position normalization must clamp to list bounds, not loop from end to start'
);

assert(
  /signedOffset\(index, value\)\s*{[\s\S]*return index - this\.normalizePosition\(value\);[\s\S]*}/.test(
    library
  ) &&
    !library.includes('const half = Math.floor(total / 2)'),
  'Cover Flow offsets must use real list distance rather than shortest circular distance'
);

assert(
  library.includes('const target = clamp(center + direction, 0, total - 1);') &&
    library.includes('if (target === center) return;') &&
    !library.includes('((center + direction) % total + total) % total'),
  'Adjacent wheel steps must stop at the first and last item instead of wrapping'
);

assert(
  library.includes('const isBlockedAtEdge =') &&
    library.includes('this.flowPosition >= this.flowItems.length - 1') &&
    library.includes('this.stopWheelInertia();'),
  'Continuous wheel inertia must stop when it hits either list edge'
);

console.log('Library linear Cover Flow check passed.');
