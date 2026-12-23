/* SPDX-License-Identifier: AGPL-3.0-only
 * Derived from AppleNowPlaying by cello, Cellophane233/AppleNowPlaying
 * Source revision: fe69a72c1e7e5fac73ed4c19f20603d1dea11665; see LICENSE in this directory.
 * Modified for Aria; no BetterNCM or host DOM integration.
 */
function parseLrc(raw, includeEmpty = false) {
  const lines = new Map();
  const offset = Number(raw?.match(/\[offset:([+-]?\d+)\]/i)?.[1]) || 0;
  for (const line of (raw || '').split(/\r?\n/)) {
    const tags = [...line.matchAll(/\[(\d+):(\d{1,2})(?:[.:](\d{1,3}))?\]/g)];
    if (!tags.length) continue;
    const content = line.slice(tags[tags.length - 1].index + tags[tags.length - 1][0].length).trim();
    if (!content && !includeEmpty) continue;
    for (const [, min, sec, fraction] of tags) {
      const time = Math.max(0, +min * 60000 + +sec * 1000 + Number((fraction || '').padEnd(3, '0')) - offset);
      lines.set(time, content);
    }
  }
  return lines;
}

function nearestText(entries, time) {
  if (entries.has(time)) return entries.get(time);
  let closest = '', distance = 550;
  for (const [stamp, value] of entries) {
    if (Math.abs(stamp - time) < distance) {
      closest = value;
      distance = Math.abs(stamp - time);
    }
  }
  return closest;
}

function parseYrcWords(raw) {
  const synced = new Map();
  for (const line of (raw || '').split(/\r?\n/)) {
    const start = line.match(/^\[(\d+),(\d+)\]/);
    if (!start) continue;
    const words = [...line.matchAll(/\((\d+),(\d+),-?\d+\)(.*?)(?=\(\d+,\d+,-?\d+\)|$)/g)]
      .map(([, time, duration, word]) => ({ time: +time, duration: +duration, text: word }));
    const content = words.map(word => word.text).join('').trim();
    if (content && words.some(word => word.duration > 0 && word.text.trim())) {
      synced.set(+start[1], { content, words, end: +start[1] + +start[2] });
    }
  }
  return synced;
}

export function parseNativeLyrics(payload, preferWords = true) {
  const original = parseLrc(payload.lrc?.lyric, true);
  const translated = parseLrc(payload.tlyric?.lyric);
  const wordTranslations = parseLrc(payload.ytlrc?.lyric);
  const roman = parseLrc(payload.romalrc?.lyric);
  const wordRoman = parseLrc(payload.yromalrc?.lyric);
  const synced = parseYrcWords(payload.yrc?.lyric);
  const timedRoman = parseYrcWords(payload.yromalrc?.lyric);
  const originalCount = [...original.values()].filter(Boolean).length;
  const usingYrc = preferWords && synced.size > 0 && synced.size >= originalCount * .7;
  if (!usingYrc && !originalCount) return [];
  return [...(usingYrc ? synced : original).entries()].sort(([a], [b]) => a - b).map(([time, row]) => {
    let content = typeof row === 'string' ? row : row.content;
    const words = row.words || [];
    const reading = usingYrc && nearestText(timedRoman, time);
    const backing = content.match(/^(?:\((.+)\)|（(.+)）)$/);
    let translation = (usingYrc && nearestText(wordTranslations, time)) || nearestText(translated, time) || '';
    if (backing) {
      content = (backing[1] || backing[2]).trim();
      const first = words.find(word => word.text.trim());
      const last = [...words].reverse().find(word => word.text.trim());
      if (first) first.text = first.text.replace(/^\s*[（(]\s*/, '');
      if (last) last.text = last.text.replace(/\s*[）)]\s*$/, '');
      translation = translation.replace(/^\s*[（(](.+)[）)]\s*$/, '$1');
    }
    return {
      time, end: row.end, content, words, translation,
      romanWords: reading?.words,
      roman: reading?.content || (usingYrc && nearestText(wordRoman, time)) || nearestText(roman, time) || '',
      side: backing ? 'right' : 'left', backing: !!backing, backingLines: [],
    };
  });
}

// Last line at or before the audio clock, without scanning on every word frame.
export function lineAt(lines, time) {
  let left = 0, right = lines.length;
  while (left < right) {
    const middle = (left + right) >>> 1;
    if (lines[middle].time <= time) left = middle + 1;
    else right = middle;
  }
  return left - 1;
}
