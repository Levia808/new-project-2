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
  library.includes('clickMotionFrame: null') &&
    library.includes("'is-click-motion': this.clickMotionFrame !== null") &&
    library.includes('this.clickMotionFrame = window.requestAnimationFrame(tick)'),
  'Library Cover Flow click switching must have its own animation-frame driven motion state'
);

assert(
  /onCoverClick\(index\)\s*{[\s\S]*const wasClickAnimating = this\.clickMotionFrame !== null;[\s\S]*if \(wasClickAnimating\) this\.markInterrupted\(\);[\s\S]*if \(index !== this\.centerIndex\) {[\s\S]*this\.animateClickToCover\(index\);[\s\S]*return;[\s\S]*}/.test(
    library
  ),
  'Clicking a non-centered cover must animate toward it from the current visual position instead of jumping directly'
);

assert(
  /animateClickToCover\(index\)\s*{[\s\S]*this\.stopClickMotion\(false\);[\s\S]*this\.clickMotionFrom = this\.flowPosition;[\s\S]*this\.clickMotionTo = this\.clickMotionTargetPosition\(index\);[\s\S]*this\.flowPosition = this\.normalizePosition\([\s\S]*this\.clickMotionFrom \+[\s\S]*this\.flowPosition = index;[\s\S]*}/.test(
    library
  ),
  'Click motion must interpolate flowPosition and only settle to the target index after the animation completes'
);

assert(
  library.includes('if (this.clickMotionFrame) {') &&
    library.includes('window.cancelAnimationFrame(this.clickMotionFrame);') &&
    library.includes('this.stopClickMotion(false);') &&
    library.includes('this.markInterrupted();'),
  'Click motion must be cancelable so rapid clicks and wheel input can interrupt without snapping'
);

assert(
  /\.coverflow\.is-click-motion \.flow-card\s*{[\s\S]*--flow-duration:\s*0ms;[\s\S]*--flow-ease:\s*linear;[\s\S]*}/.test(
    library
  ),
  'Animation-frame driven click motion must not also stack CSS transform transitions on each frame'
);

console.log('Library Cover Flow click motion interrupt check passed.');
