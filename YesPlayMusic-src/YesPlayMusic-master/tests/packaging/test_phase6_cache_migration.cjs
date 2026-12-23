'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { migrateLegacyCache } = require('../../src/utils/cacheMigration.cjs');

function createLegacyTable(records) {
  const table = {
    orderBy(key) {
      return makeQuery(record => record[key] !== undefined, (a, b) => a[key] - b[key]);
    },
    where(key) {
      return {
        above(value) {
          return makeQuery(record => record[key] > value, (a, b) => a[key] - b[key]);
        },
      };
    },
    async bulkDelete(ids) {
      const remove = new Set(ids);
      for (let i = records.length - 1; i >= 0; i--) {
        if (remove.has(records[i].id)) records.splice(i, 1);
      }
    },
  };
  function makeQuery(predicate, compare) {
    let count = Infinity;
    return {
      limit(value) { count = value; return this; },
      async toArray() { return records.filter(predicate).sort(compare).slice(0, count); },
    };
  }
  return table;
}

function createAudioCache(existing = []) {
  const records = new Map(existing.map(item => [item.id, item]));
  return {
    records,
    async has(id) { return records.has(id); },
    async put(entry, source, limit) {
      if (source.size > limit) return false;
      records.set(entry.id, { ...entry, source });
      return true;
    },
  };
}

function legacy(id, size, createTime = id) {
  return { id, name: `track ${id}`, bitRate: 320000, from: 'netease', createTime, source: { size } };
}

test('copies old records in bounded batches, preserves LRU timestamps, then removes originals', async () => {
  const records = [legacy(1, 4, 123), legacy(2, 5, 456)];
  const legacyTable = createLegacyTable(records);
  const audioCache = createAudioCache();
  let yields = 0;
  const result = await migrateLegacyCache({
    legacyTable, audioCache, limit: 10, batchSize: 1, yieldControl: async () => { yields++; },
  });
  assert.deepEqual(result, { copied: 2, alreadyPresent: 0, oversized: 0, skipped: 0, complete: true });
  assert.equal(yields, 2);
  assert.equal(audioCache.records.get(1).accessed, 123);
  assert.deepEqual(records, []);
});

test('failed copy keeps every original record for retry and fallback reads', async () => {
  const records = [legacy(1, 4), legacy(2, 5)];
  const legacyTable = createLegacyTable(records);
  const audioCache = createAudioCache();
  audioCache.put = async (entry, source) => {
    if (entry.id === 2) throw new Error('quota');
    audioCache.records.set(entry.id, { ...entry, source });
    return true;
  };
  await assert.rejects(migrateLegacyCache({ legacyTable, audioCache, limit: 10, batchSize: 1 }), /quota/);
  assert.deepEqual(records.map(record => record.id), [1, 2]);
  assert.equal(audioCache.records.has(1), true);
});

test('retry is idempotent and drops only entries already present or larger than the configured cache limit', async () => {
  const records = [legacy(1, 4), legacy(2, 12), legacy(3, 5)];
  const legacyTable = createLegacyTable(records);
  const audioCache = createAudioCache([{ id: 1 }]);
  const result = await migrateLegacyCache({ legacyTable, audioCache, limit: 10, batchSize: 1 });
  assert.deepEqual(result, { copied: 1, alreadyPresent: 1, oversized: 1, skipped: 0, complete: true });
  assert.deepEqual(records, []);
  assert.equal(audioCache.records.has(3), true);
});

test('stopping before final cleanup leaves the legacy database intact', async () => {
  const records = [legacy(1, 4), legacy(2, 5)];
  const legacyTable = createLegacyTable(records);
  const audioCache = createAudioCache();
  let checks = 0;
  const result = await migrateLegacyCache({
    legacyTable, audioCache, limit: 10, batchSize: 1,
    shouldStop: () => ++checks > 4,
    yieldControl: async () => {},
  });
  assert.equal(result.complete, false);
  assert.equal(records.length, 2);
});

test('waits for an active cache job and removes the legacy duplicate only after it lands', async () => {
  const records = [legacy(1, 4)];
  const audioCache = createAudioCache();
  const job = { task: Promise.resolve().then(() => audioCache.records.set(1, { id: 1 })) };
  const result = await migrateLegacyCache({
    legacyTable: createLegacyTable(records), audioCache,
    cacheJobs: new Map([[1, job]]), limit: 10,
  });
  assert.equal(result.alreadyPresent, 1);
  assert.deepEqual(records, []);
});
