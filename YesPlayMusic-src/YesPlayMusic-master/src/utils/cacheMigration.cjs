'use strict';

function sourceSize(source) {
  if (source && Number.isFinite(source.size)) return source.size;
  if (source && Number.isFinite(source.byteLength)) return source.byteLength;
  return 0;
}

function toBlob(source) {
  if (typeof Blob !== 'undefined' && source instanceof Blob) return source;
  if (source instanceof ArrayBuffer || ArrayBuffer.isView(source)) {
    return new Blob([source]);
  }
  return source;
}

function yieldToEventLoop() {
  return new Promise(resolve => setTimeout(resolve, 0));
}

async function migrateLegacyCache({
  legacyTable,
  audioCache,
  cacheJobs,
  limit,
  getLimit,
  shouldStop = () => false,
  batchSize = 20,
  yieldControl = yieldToEventLoop,
}) {
  const readLimit = () => {
    const current = getLimit ? getLimit() : limit;
    if (!Number.isSafeInteger(current) || current <= 0) {
      throw new RangeError('Cache migration limit must be a positive integer');
    }
    return current;
  };
  readLimit();
  if (!Number.isSafeInteger(batchSize) || batchSize <= 0) {
    throw new RangeError('Cache migration batch size must be a positive integer');
  }

  const deleteIds = [];
  const result = { copied: 0, alreadyPresent: 0, oversized: 0, skipped: 0, complete: false };
  let lastId;

  while (!shouldStop()) {
    const query = lastId === undefined
      ? legacyTable.orderBy('id')
      : legacyTable.where('id').above(lastId);
    const records = await query.limit(batchSize).toArray();
    if (!records.length) break;

    for (const record of records) {
      lastId = record.id;
      if (shouldStop()) return result;
      const id = Number(record.id);
      const source = record.source;
      const size = sourceSize(source);
      if (!Number.isSafeInteger(id) || id <= 0 || !source || size <= 0) {
        result.skipped++;
        continue;
      }

      const activeJob = cacheJobs ? cacheJobs.get(id) : undefined;
      if (activeJob && activeJob.task) await activeJob.task;
      if (shouldStop()) return result;
      if (await audioCache.has(id)) {
        deleteIds.push(record.id);
        result.alreadyPresent++;
        continue;
      }
      const activeLimit = readLimit();
      if (size > activeLimit) {
        deleteIds.push(record.id);
        result.oversized++;
        continue;
      }

      const createdAt = Number(record.createTime);
      const stored = await audioCache.put({
        id,
        name: record.name,
        bitRate: record.bitRate,
        from: record.from,
        accessed: Number.isFinite(createdAt) && createdAt > 0 ? createdAt : 0,
      }, toBlob(source), activeLimit);
      if (stored) {
        deleteIds.push(record.id);
        result.copied++;
      } else {
        result.skipped++;
      }
    }

    await yieldControl();
  }

  if (shouldStop()) return result;
  for (let index = 0; index < deleteIds.length; index += batchSize) {
    if (shouldStop()) return result;
    await legacyTable.bulkDelete(deleteIds.slice(index, index + batchSize));
  }
  result.complete = result.skipped === 0;
  return result;
}

module.exports = { migrateLegacyCache };
