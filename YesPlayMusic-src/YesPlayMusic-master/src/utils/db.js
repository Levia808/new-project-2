import Dexie from 'dexie';
import store from '@/store';
import { audioCacheLimit, createAudioCache } from './audioCache';
import { migrateLegacyCache } from './cacheMigration.cjs';

const db = new Dexie('yesplaymusic');

db.version(4).stores({
  trackDetail: '&id, updateTime',
  lyric: '&id, updateTime',
  album: '&id, updateTime',
});

db.version(3)
  .stores({
    trackSources: '&id, createTime',
  })
  .upgrade(tx =>
    tx
      .table('trackSources')
      .toCollection()
      .modify(
        track => !track.createTime && (track.createTime = new Date().getTime())
      )
  );

db.version(1).stores({
  trackSources: '&id',
});

const audioCache = createAudioCache();
const cacheJobs = new Map();
const MAX_CACHE_ITEM_BYTES = 128 * 1024 * 1024;
let clearing;
let legacyCacheMigration;

async function readCacheBlob(url, controller, limit) {
  const response = await fetch(url, { signal: controller.signal });
  if (!response.ok || response.status !== 200 || !response.body) return null;
  if (Number(response.headers.get('Content-Length')) > limit) {
    controller.abort();
    return null;
  }
  const reader = response.body.getReader();
  const chunks = [];
  let bytes = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > limit) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  return new Blob(chunks, { type: response.headers.get('Content-Type') || '' });
}

export function cacheTrackSource(track, url, bitRate, from = 'netease') {
  if (!process.env.IS_ELECTRON || clearing) return;
  const id = Number(track.id);
  if (!Number.isSafeInteger(id) || id <= 0) return;
  if (cacheJobs.has(id)) return cacheJobs.get(id).task;
  if (cacheJobs.size >= 2) return;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30000);
  const task = (async () => {
    if ((await audioCache.has(id)) || (await db.trackSources.where('id').equals(id).count())) return;
    if (controller.signal.aborted) return;
    const limit = audioCacheLimit(store.state.settings.cacheLimit);
    const source = await readCacheBlob(url, controller, Math.min(limit, MAX_CACHE_ITEM_BYTES));
    if (source && !controller.signal.aborted) {
      await audioCache.put({ id, name: track.name, bitRate, from }, source,
        audioCacheLimit(store.state.settings.cacheLimit));
    }
  })().catch(error => {
    if (!controller.signal.aborted) console.warn('Audio cache write failed:', error.name);
  }).finally(() => {
    clearTimeout(timeout);
    cacheJobs.delete(id);
  });
  cacheJobs.set(id, { controller, task });
  return task;
}

export async function getTrackSource(id) {
  if (!process.env.IS_ELECTRON || clearing) return null;
  try {
    return (await audioCache.get(Number(id))) ?? (await db.trackSources.get(Number(id))) ?? null;
  } catch (error) {
    // A cache failure must not prevent the normal network playback path.
    console.warn('Audio cache read failed:', error.name);
    return null;
  }
}

export function migrateLegacyAudioCache(limit = store.state.settings.cacheLimit) {
  if (!process.env.IS_ELECTRON || clearing) return Promise.resolve(null);
  if (legacyCacheMigration) return legacyCacheMigration;

  legacyCacheMigration = migrateLegacyCache({
    legacyTable: db.trackSources,
    audioCache,
    cacheJobs,
    getLimit: () => audioCacheLimit(store.state.settings.cacheLimit),
    shouldStop: () => Boolean(clearing),
  }).finally(() => {
    legacyCacheMigration = null;
  });
  return legacyCacheMigration;
}

export function trimAudioCache(limit) {
  return audioCache.trim(audioCacheLimit(limit));
}
function writeMetadata(table, records, limit) {
  return db.transaction('rw', table, async () => {
    await table.bulkPut(records);
    const excess = (await table.count()) - limit;
    if (excess > 0) {
      const expiredIds = await table.orderBy('updateTime').limit(excess).primaryKeys();
      await table.bulkDelete(expiredIds);
    }
  }).catch(error => console.warn('Metadata cache write failed:', error.name));
}

export function cacheTrackDetails(tracks, privileges) {
  const byId = new Map(privileges.map(item => [item.id, item]));
  const updateTime = Date.now();
  return writeMetadata(db.trackDetail, tracks.map(track => ({
    id: Number(track.id), detail: track, privileges: byId.get(track.id), updateTime,
  })), 12000);
}

export async function getTrackDetailFromCache(ids) {
  const tracks = await db.trackDetail.bulkGet(ids.map(Number));
  if (tracks.some(track => !track)) return undefined;
  return {
    songs: tracks.map(track => track.detail),
    privileges: tracks.map(track => track.privileges),
  };
}
export function cacheLyric(id, lyrics) {
  return writeMetadata(db.lyric, [{ id: Number(id), lyrics, updateTime: Date.now() }], 2000);
}

export function getLyricFromCache(id) {
  return db.lyric.get(Number(id)).then(result => {
    if (!result) return undefined;
    return result.lyrics;
  });
}

export function cacheAlbum(id, album) {
  return writeMetadata(db.album, [{ id: Number(id), album, updateTime: Date.now() }], 2000);
}

export function getAlbumFromCache(id) {
  return db.album.get(Number(id)).then(result => {
    if (!result) return undefined;
    return result.album;
  });
}

export async function countDBSize() {
  const { bytes, length } = await audioCache.stats();
  let legacyBytes = 0;
  let legacyLength = 0;
  // The old format has no size metadata. Only an explicit cache view scans its records.
  await db.trackSources.each(track => {
    legacyBytes += track.source?.byteLength ?? track.source?.size ?? 0;
    legacyLength++;
  });
  return { bytes: bytes + legacyBytes, length: length + legacyLength };
}

export function clearDB() {
  if (clearing) return clearing;
  const pending = Array.from(cacheJobs.values());
  for (const job of pending) job.controller.abort();
  const pendingMigration = legacyCacheMigration;
  clearing = Promise.all(pending.map(job => job.task))
    .then(() => pendingMigration)
    .then(() => Promise.all([
      audioCache.clear(),
      db.transaction('rw', db.tables, () => Promise.all(db.tables.map(table => table.clear()))),
    ]))
    .finally(() => { clearing = null; });
  return clearing;
}
