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
  !library.includes('class="cover-title-label"') &&
    !library.includes('.cover-title-label') &&
    /<div class="cover-front">\s*<div class="cover-art">[\s\S]*<\/div>\s*<\/div>\s*<div class="cover-back">/.test(
      library
    ),
  'Cover cards must not carry moving title/meta text under the artwork'
);

assert(
  /<div[\s\S]*class="flow-fixed-footer"[\s\S]*--flow-progress[\s\S]*<strong>{{ centerItem\.title }}<\/strong>[\s\S]*<span>{{ centerItem\.meta }}<\/span>/.test(
    library
  ),
  'The selected cover title and meta must render in a fixed footer outside moving cards'
);

assert(
  library.includes('flowProgressTotal()') &&
    library.includes("this.flowType !== 'likedTracks'") &&
    library.includes('this.liked.songDetailTrackIds.length') &&
    library.includes('this.liked.songs.length') &&
    library.includes('this.flowItems.length'),
  'The footer progress total must use all red-heart song ids, falling back to loaded flow items only when necessary'
);

assert(
  library.includes('ref="flowProgressTrack"') &&
    library.includes('role="slider"') &&
    library.includes(':aria-valuemax="flowProgressTotal"') &&
    library.includes('@pointerdown.stop.prevent="beginProgressPointerDrag"') &&
    library.includes('flowProgressCurrent()') &&
    library.includes('flowProgressPercent()'),
  'The fixed footer must expose a horizontal standalone progress slider driven by the full collection progress'
);

assert(
  /\.flow-fixed-footer\s*{[\s\S]*position:\s*absolute;[\s\S]*bottom:\s*clamp/.test(
    library
  ) && /\.flow-card\s*{[\s\S]*aspect-ratio:\s*1;/.test(library),
  'The footer must stay fixed at the stage bottom while cards remain square artwork surfaces'
);

console.log('Library Cover Flow fixed information layout check passed.');
