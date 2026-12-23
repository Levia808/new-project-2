const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const library = read('src', 'views', 'library.vue');

assert(
  library.includes("window.addEventListener('resize', this.scheduleFlowLayoutUpdate") &&
    library.includes(
      "window.addEventListener(\n          'orientationchange',\n          this.scheduleFlowLayoutUpdate"
    ) &&
    library.includes("window.removeEventListener('resize', this.scheduleFlowLayoutUpdate)") &&
    library.includes(
      "window.removeEventListener(\n        'orientationchange',\n        this.scheduleFlowLayoutUpdate"
    ),
  'Cover Flow layout must update on both window resize and orientation changes'
);

assert(
  library.includes('const viewportShortSide = Math.min(') &&
    library.includes('const cardByWidth =') &&
    library.includes('const cardByHeight =') &&
    library.includes('const cardByShortSide =') &&
    library.includes('const minCard = clamp(layoutWidth * 0.36, 156, 220)') &&
    library.includes('const maxCard = clamp(') &&
    library.includes(
      'Math.min(cardByWidth, cardByHeight, cardByShortSide)'
    ),
  'Cover Flow card size must be clamped from container width, available height, and viewport short side'
);

assert(
  library.includes("'--flow-card-size': `${this.flowLayout.cardSize}px`") &&
    library.includes('width: var(--flow-card-size') &&
    library.includes('aspect-ratio: 1;') &&
    library.includes('height: var(--flow-card-size'),
  'Flow card CSS must consume the responsive card size variable and keep the artwork square'
);

assert(
  library.includes('this.flowResizeObserver = new ResizeObserver(') &&
    library.includes('this.scheduleFlowLayoutUpdate') &&
    library.includes('window.requestAnimationFrame(() => {') &&
    library.includes('this.updateFlowLayout();'),
  'Cover Flow resize work must be observed and animation-frame throttled'
);

console.log('Library Cover Flow responsive size check passed.');
