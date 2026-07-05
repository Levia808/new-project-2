const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const read = relativePath =>
  fs.readFileSync(path.join(root, relativePath), 'utf8');

const explore = read(path.join('src', 'views', 'explore.vue'));
const playlist = read(path.join('src', 'views', 'playlist.vue'));
const pageTabs = read(path.join('src', 'components', 'PageTabs.vue'));

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

for (const [name, source] of [
  ['explore', explore],
  ['playlist', playlist],
]) {
  assert(
    source.includes('const PAGE_SIZE = 20;'),
    `${name} missing 20 item page size`
  );
  assert(
    source.includes('const MAX_AUTO_PAGES = 5;'),
    `${name} missing 5 visible page window`
  );
  assert(
    source.includes("import PageTabs from '@/components/PageTabs.vue';"),
    `${name} missing PageTabs import`
  );
  assert(!source.includes('class="load-more"'), `${name} still has load-more`);
  assert(
    !source.includes("$t('explore.loadMore')"),
    `${name} still renders load more copy`
  );
}

assert(
  explore.includes(':items="pagedPlaylists"'),
  'explore must render only paged playlists'
);
assert(
  explore.includes('playlistTotalPages()'),
  'explore missing total page calculation'
);
assert(
  !explore.includes('MAX_ITEMS') && !explore.includes('limitedPlaylists'),
  'explore must not hard-cap playlists to 100 items'
);
assert(
  explore.includes('loadedPages + (this.hasMore ? 1 : 0)'),
  'explore must expose the next unloaded page'
);
assert(
  explore.includes('return this.playlists.slice(start, start + PAGE_SIZE);'),
  'explore must slice loaded playlist rows without a hard cap'
);
assert(
  explore.includes('v-model="playlistPage"'),
  'explore missing page tab binding'
);
assert(
  explore.includes('playlistPage()') && explore.includes('scrollToTop()'),
  'explore must scroll to top when the page changes'
);
assert(
  explore.includes(':show-overflow="hasPlaylistOverflow"'),
  'explore missing overflow ellipsis binding'
);
assert(
  explore.includes('loadMoreUntilPlaylistPage'),
  'explore must auto-load to the selected page'
);

assert(
  playlist.includes(':tracks="pagedTracks"'),
  'playlist must render only paged tracks'
);
assert(
  playlist.includes('trackTotalPages()'),
  'playlist missing total page calculation'
);
assert(
  !playlist.includes('MAX_TRACKS') && !playlist.includes('limitedTracks'),
  'playlist must not hard-cap tracks to 100 items'
);
assert(
  playlist.includes(
    'return this.filteredTracks.slice(start, start + PAGE_SIZE);'
  ),
  'playlist must slice track rows'
);
assert(
  playlist.includes('v-model="trackPage"'),
  'playlist missing page tab binding'
);
assert(
  playlist.includes('trackPage()') && playlist.includes('scrollToTop()'),
  'playlist must scroll to top when the page changes'
);
assert(
  playlist.includes('normalizeTrackPage()'),
  'playlist must avoid empty out-of-range pages'
);
assert(
  playlist.includes(':show-overflow="hasTrackOverflow"'),
  'playlist missing overflow ellipsis binding'
);
assert(
  playlist.includes('this.playlist.trackCount || this.filteredTracks.length'),
  'playlist must calculate pages from the full playlist size'
);
assert(
  playlist.includes('loadMoreUntilTrackPage'),
  'playlist must auto-load to the selected page'
);
assert(
  !playlist.includes('loadMore(500)'),
  'playlist search must not load 500 tracks'
);

assert(
  pageTabs.includes('<span>...</span>'),
  'PageTabs must render an ellipsis overflow placeholder'
);
assert(
  pageTabs.includes('maxVisiblePages'),
  'PageTabs missing visible page cap prop'
);
assert(pageTabs.includes('showOverflow'), 'PageTabs missing overflow prop');
assert(
  pageTabs.includes('this.value - halfWindow'),
  'PageTabs must center visible pages around the selected page'
);
assert(
  pageTabs.includes('this.totalPages - pageCount + 1'),
  'PageTabs must clamp the centered page window near the end'
);
assert(
  pageTabs.includes('lastVisiblePage < this.totalPages'),
  'PageTabs ellipsis must reflect pages after the visible window'
);

for (const whiteAccent of [
  'background-color: #ffffff;',
  'border-color: #ffffff;',
  'color: #ffffff;',
  'rgba(255, 255, 255, 0.1)',
]) {
  assert(
    pageTabs.includes(whiteAccent),
    `PageTabs white accent missing: ${whiteAccent}`
  );
}

assert(
  !pageTabs.includes('#0a3cff'),
  'PageTabs must not keep the original blue accent'
);

console.log('Page tabs 20-row contract check passed.');
