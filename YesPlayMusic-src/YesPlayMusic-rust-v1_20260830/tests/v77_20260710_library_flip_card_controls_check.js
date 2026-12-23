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
  library.includes('@wheel="onCardWheel($event, entry.item)"') &&
    library.includes('if (this.flippedKey !== item.key) return;') &&
    library.includes('event.stopPropagation();') &&
    library.includes("hoveredCard.classList.contains('is-flipped')") &&
    library.includes('trackList.scrollTop += rawDelta'),
  'Cover card wheel events must stay inside the card only after it is flipped'
);

assert(
  !library.includes('class="back-toolbar"') &&
    !library.includes('class="back-toolbar-button') &&
    !library.includes('@click.stop="playCoverList(entry.item)"') &&
    !library.includes('@click.stop="queueCoverList(entry.item)"') &&
    !library.includes('@click.stop="openCoverDetail(entry.item)"'),
  'Flipped card top toolbar controls must stay removed'
);

assert(
  library.includes('class="track-actions"') &&
    library.includes('icon-class="list"') &&
    library.includes('icon-class="plus"') &&
    library.includes('@click.stop="queueCoverTrack(track)"') &&
    library.includes('@click.stop="addCoverTrackToPlaylist(track)"') &&
    /isCoverTrackLiked\(track\)[\s\S]*\? 'heart-solid'[\s\S]*: 'heart'/.test(
      library
    ),
  'Flipped card controls must use graphical svg-icon buttons'
);

assert(
  !library.includes('>播放</button>') &&
    !library.includes('>队列</button>') &&
    !library.includes('>歌单</button>') &&
    !library.includes('>喜欢</button>'),
  'Flipped card controls must not render text buttons'
);

assert(
  library.includes('overflow-y: auto;') &&
    library.includes('overscroll-behavior: contain;') &&
    library.includes('scrollbar-width: thin;') &&
    library.includes('tracks.slice(0, 80)') &&
    library.includes('const desiredCount = Math.min(trackIds.length, 80);') &&
    library.includes('tracks.length >= desiredCount') &&
    library.includes('.slice(0, desiredCount)') &&
    !library.includes('tracks.length >= 8'),
  'Flipped card track list must support long album and playlist scrolling'
);

assert(
  library.includes('<template v-if="isFlippedEntry(entry)">') &&
    library.includes('isFlippedEntry(entry)') &&
    /isFlippedEntry\(entry\)\s*{[\s\S]*entry\.item\.key === this\.flippedKey[\s\S]*entry\.index === this\.centerIndex/.test(
      library
    ),
  'Flipped card detail DOM must only mount for the active center card'
);

console.log('Library flip card controls check passed.');
