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
const actions = read('src', 'store', 'actions.js');

assert(
  library.includes('v-for="entry in visibleFlowItems"') &&
    !library.includes('v-for="entry in flowItems"') &&
    !library.includes('v-for="item in flowItems"') &&
    library.includes('const FLOW_VISIBLE_CARD_RADIUS = 4;') &&
    library.includes('let slot = -FLOW_VISIBLE_CARD_RADIUS') &&
    library.includes('slot <= FLOW_VISIBLE_CARD_RADIUS'),
  'Cover Flow must render only a fixed visible window instead of mounting every library item'
);

assert(
  library.includes('shouldPauseCoverImageQueue()') &&
    library.includes('this.wheelFrame') &&
    library.includes('this.clickMotionFrame') &&
    library.includes('this.stepMotionMode') &&
    library.includes('this.progressDragActive') &&
    library.includes('this.progressDragPendingIndex !== null') &&
    library.includes('FLOW_COVER_IMAGE_IDLE_DELAY') &&
    library.includes('FLOW_COVER_IMAGE_BATCH_DELAY') &&
    library.includes('const paused = this.shouldPauseCoverImageQueue();') &&
    library.includes('if (!paused || this.coverImageRenderKeys[key])') &&
    /shouldRenderCoverImage\(index\)\s*{[\s\S]*shouldPauseCoverImageQueue\(\)[\s\S]*coverImageRenderKeys\[key\][\s\S]*isImmediateCoverImage\(index\)/.test(
      library
    ),
  'High-resolution covers must not be introduced while wheel/click/drag motion is active, but already-rendered covers should stay mounted'
);

assert(
  library.includes('coverPreviewSrc(item)') &&
    library.includes('this.resizeCover(item.cover, 96)') &&
    /<img[\s\S]*class="cover-preview-static"[\s\S]*:src="coverPreviewSrc\(entry\.item\)"[\s\S]*draggable="false"/.test(
      library
    ) &&
    /<ProgressiveImage[\s\S]*v-if="shouldRenderCoverImage\(entry\.index\)"/.test(
      library
    ),
  'Every artwork card must keep a real low-resolution cover beneath the staged high-resolution image'
);

assert(
  actions.includes('const INITIAL_LIKED_SONG_DETAILS = 200;') &&
    actions.includes('const LIKED_SONG_DETAIL_REQUEST_CHUNK_SIZE = 100;') &&
    actions.includes('const LIKED_SONG_DETAIL_BATCH_SIZE = 64;') &&
    library.includes('const LIKED_SONG_LOAD_IDLE_DELAY = 140;') &&
    library.includes('likedSongLoadPromise') &&
    library.includes("dispatch('fetchMoreLikedSongsWithDetails')"),
  'Liked-song pagination must stay incremental and single-flight so large libraries do not block scrolling'
);

assert(
  library.includes('activeDetailTracks()') &&
    library.includes('return this.detailTracks(this.centerItem);') &&
    library.includes('v-for="(track, trackIndex) in activeDetailTracks"') &&
    library.includes('likedSongIDSet()') &&
    library.includes('return new Set(this.liked.songs || []);') &&
    library.includes('this.likedSongIDSet.has(trackID)') &&
    !library.includes('this.liked.songs.includes(trackID)'),
  'Flipped-card rendering must cache the active track list and liked-song lookup instead of doing repeated linear work per row'
);

console.log('Library Cover Flow runtime budget check passed.');
