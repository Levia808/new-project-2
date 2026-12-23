const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(...parts) {
  return fs.readFileSync(path.join(root, ...parts), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const actions = read('src', 'store', 'actions.js');
const state = read('src', 'store', 'state.js');
const library = read('src', 'views', 'library.vue');

assert(
  actions.includes('const INITIAL_LIKED_SONG_DETAILS = 200;') &&
    actions.includes('const LIKED_SONG_DETAIL_REQUEST_CHUNK_SIZE = 100;') &&
    !actions.includes('const MAX_LIKED_SONG_DETAILS = 200;') &&
    actions.includes('const LIKED_SONG_DETAIL_BATCH_SIZE = 64;'),
  'Liked song details must keep a fast initial page, preserve 100-id API request chunks, and append smaller follow-up batches instead of using a hard maximum of 200 songs'
);

assert(
  actions.includes('fetchMoreLikedSongsWithDetails') &&
    actions.includes('songsWithDetailsLoadedCount') &&
    actions.includes('songDetailTrackIds') &&
    actions.includes('nextTrackIds = trackIds.slice(') &&
    actions.includes(
      'data: (state.liked.songsWithDetails || []).concat(songs)'
    ),
  'Store must expose an incremental liked-song detail loader that appends the next track-id batch'
);

assert(
  state.includes('songDetailTrackIds: []') &&
    state.includes('songsWithDetailsLoadedCount: 0') &&
    state.includes('songsWithDetailsLoading: false') &&
    state.includes('songsWithDetailsFinished: true'),
  'Liked-song pagination state must be explicit so scrolling can continue from the last requested track id'
);

assert(
  library.includes(
    'maybeLoadMoreLikedSongDetails({ immediate = false } = {})'
  ) &&
    library.includes('shouldLoadMoreLikedSongDetails()') &&
    library.includes('const LIKED_SONG_PREFETCH_THRESHOLD = 18;') &&
    library.includes('const LIKED_SONG_LOAD_IDLE_DELAY = 140;') &&
    library.includes('likedSongLoadTimer') &&
    library.includes('likedSongLoadPromise') &&
    library.includes("this.flowType !== 'likedTracks'") &&
    library.includes(
      'this.centerIndex < loadedTotal - LIKED_SONG_PREFETCH_THRESHOLD'
    ) &&
    library.includes(".dispatch('fetchMoreLikedSongsWithDetails')"),
  'Library Cover Flow must request more red-heart song details near the loaded tail through a delayed, single-flight loader'
);

assert(
  library.includes('this.maybeLoadMoreLikedSongDetails();') &&
    library.includes('const isBlockedAtEdge =') &&
    library.includes(
      'this.maybeLoadMoreLikedSongDetails({ immediate: true });'
    ),
  'Linear Cover Flow edge handling must still trigger immediate red-heart loading when the current loaded tail is reached'
);

console.log('Liked song incremental loading check passed.');
