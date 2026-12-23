function tryLoadNativeCore() {
  try {
    if (typeof window === 'undefined' || typeof window.require !== 'function') {
      return null;
    }
    const fs = window.require('fs');
    const path = window.require('path');
    const runtimeProcess = window.require('process');
    const candidates = [
      path.join(runtimeProcess.resourcesPath, 'perf-core', 'perf_core.node'),
      path.join(process.cwd(), 'rust', 'target', 'debug', 'perf_core.node'),
      path.join(process.cwd(), 'rust', 'target', 'release', 'perf_core.node'),
      path.join(process.cwd(), 'rust', 'perf-core', 'target', 'debug', 'perf_core.node'),
      path.join(process.cwd(), 'rust', 'perf-core', 'target', 'release', 'perf_core.node'),
      path.join(process.cwd(), 'rust', 'target', 'debug', 'perf_core.win32-x64-msvc.node'),
      path.join(process.cwd(), 'rust', 'target', 'release', 'perf_core.win32-x64-msvc.node'),
      path.join(process.cwd(), 'rust', 'perf-core', 'target', 'debug', 'perf_core.win32-x64-msvc.node'),
      path.join(process.cwd(), 'rust', 'perf-core', 'target', 'release', 'perf_core.win32-x64-msvc.node'),
    ];
    const candidate = candidates.find(item => fs.existsSync(item));
    if (!candidate) return null;
    return window.require(candidate);
  } catch {
    return null;
  }
}

const nativeCore = tryLoadNativeCore();

function dedupeByIdJs(existingItems, incomingItems) {
  const seen = new Set((existingItems || []).map(item => item && item.id).filter(Boolean));
  const unique = [];

  for (const item of incomingItems || []) {
    if (!item || !item.id) continue;
    if (seen.has(item.id)) continue;
    seen.add(item.id);
    unique.push(item);
  }

  return unique;
}

function filterRecentItemsJs(items, keyword, stableRecent) {
  const needle = String(keyword || '').trim().toLowerCase();
  const filtered = (items || [])
    .filter(item => {
      if (!needle) return true;
      return `${item.title || ''} ${item.meta || ''}`
        .toLowerCase()
        .includes(needle);
    })
    .slice();

  filtered.sort((a, b) => {
    if (stableRecent) {
      return Number(a.order || 0) - Number(b.order || 0);
    }
    return (
      Number(b.date || 0) - Number(a.date || 0) ||
      Number(a.order || 0) - Number(b.order || 0)
    );
  });

  return filtered;
}

export function filterRecentItems(items, keyword, stableRecent) {
  if (nativeCore && typeof nativeCore.filterRecentItems === 'function') {
    return nativeCore.filterRecentItems(items, keyword, stableRecent);
  }
  return filterRecentItemsJs(items, keyword, stableRecent);
}

export function dedupeById(existingItems, incomingItems) {
  if (nativeCore && typeof nativeCore.dedupeById === 'function') {
    return nativeCore.dedupeById(existingItems, incomingItems);
  }
  return dedupeByIdJs(existingItems, incomingItems);
}
