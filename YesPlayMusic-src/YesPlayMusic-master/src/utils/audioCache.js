import Dexie from 'dexie';

export const MAX_AUDIO_CACHE_MIB = 8192;
const MIB = 1024 * 1024;

export function audioCacheLimit(value) {
  return (Number.isFinite(value) && value > 0
    ? Math.min(value, MAX_AUDIO_CACHE_MIB)
    : MAX_AUDIO_CACHE_MIB) * MIB;
}

export function createAudioCache(name = 'aria-audio-cache') {
  // Leave the old IndexedDB schema intact so the prior release can still open it.
  const database = new Dexie(name);
  database.version(1).stores({ entries: '&id, accessed', audio: '&id', usage: '&id' });
  const { entries, audio, usage } = database;
  const tables = [entries, audio, usage];
  const stats = async () => ({
    bytes: (await usage.get('total'))?.bytes ?? 0,
    length: await entries.count(),
  });

  async function evict(bytes, limit) {
    while (bytes > limit) {
      const entry = await entries.orderBy('accessed').first();
      if (!entry) throw new Error('Audio cache usage is inconsistent');
      await entries.delete(entry.id);
      await audio.delete(entry.id);
      bytes -= entry.size;
    }
    return bytes;
  }

  return {
    async put(entry, source, limit) {
      const size = source.size;
      if (!size || size > limit) return false;
      return database.transaction('rw', tables, async () => {
        const total = (await usage.get('total'))?.bytes ?? 0;
        const previous = await entries.get(entry.id);
        // Remove the old row before choosing other victims; its bytes count only once.
        if (previous) await entries.delete(entry.id);
        const remaining = await evict(total - (previous?.size ?? 0), limit - size);
        const accessed = Number.isFinite(entry.accessed) ? entry.accessed : Date.now();
        await entries.put({ ...entry, accessed, size });
        await audio.put({ id: entry.id, source });
        await usage.put({ id: 'total', bytes: remaining + size });
        return true;
      });
    },
    get(id) {
      return database.transaction('rw', [entries, audio], async () => {
        const item = await audio.get(id);
        if (!item) return null;
        const entry = await entries.get(id);
        if (!entry) throw new Error('Audio cache entry missing');
        await entries.update(id, { accessed: Date.now() });
        return { ...entry, source: item.source };
      });
    },
    has(id) {
      return entries.where('id').equals(id).count().then(count => count > 0);
    },
    stats() {
      return database.transaction('r', [entries, usage], stats);
    },
    trim(limit) {
      return database.transaction('rw', tables, async () => {
        const previous = await usage.get('total');
        if (!previous || previous.bytes <= limit) return;
        const bytes = await evict(previous.bytes, limit);
        await usage.put({ id: 'total', bytes });
      });
    },
    clear() {
      return database.transaction('rw', tables, () =>
        Promise.all(tables.map(table => table.clear()))
      );
    },
    close() {
      database.close();
    },
  };
}
