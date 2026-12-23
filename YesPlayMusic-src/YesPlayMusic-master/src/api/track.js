import store from '@/store';
import request from '@/utils/request';
import { isNeteaseUrlLoggedIn } from '@/utils/auth';
import { mapTrackPlayableStatus } from '@/utils/common';
import { resolveSongUrl, normalizeNeteaseUrlQuality } from '@/api/neteaseUrl';
import {
  cacheTrackDetails,
  getTrackDetailFromCache,
  cacheLyric,
  getLyricFromCache,
} from '@/utils/db';

/**
 * 鑾峰彇闊充箰 url
 * 璇存槑 : 浣跨敤姝屽崟璇︽儏鎺ュ彛鍚?, 鑳藉緱鍒扮殑闊充箰鐨?id, 浣嗕笉鑳藉緱鍒扮殑闊充箰 url, 璋冪敤姝ゆ帴鍙? 浼犲叆鐨勯煶涔?id( 鍙涓?, 鐢ㄩ€楀彿闅斿紑 ), 鍙互鑾峰彇瀵瑰簲鐨勯煶涔愮殑 url,
 * !!!鏈櫥褰曠姸鎬佽繑鍥炶瘯鍚墖娈?杩斿洖瀛楁鍖呭惈琚埅鍙栫殑姝ｅ父姝屾洸鐨勫紑濮嬫椂闂村拰缁撴潫鏃堕棿)
 * @param {string} id - 闊充箰鐨?id锛屼緥濡?id=405998841,33894312
 */
export function getMP3(id) {
  const quality = normalizeNeteaseUrlQuality(
    store.state.settings?.musicQuality ?? '320000'
  );
  const nativeBitrateMapper = {
    standard: 128000,
    higher: 192000,
    exhigh: 320000,
    lossless: 999000,
    hires: 999000,
    jyeffect: 999000,
    sky: 999000,
    jymaster: 999000,
    dolby: 999000,
    jysurround: 999000,
  };
  const nativeBitrate =
    nativeBitrateMapper[quality] ||
    Number(store.state.settings?.musicQuality) ||
    320000;

  const fetchNativeSongUrl = () =>
    request({
      url: '/song/url',
      method: 'get',
      params: {
        id,
        br: nativeBitrate,
      },
      __skipNeteaseUrlBridge: true,
    });

  if (!isNeteaseUrlLoggedIn()) {
    return fetchNativeSongUrl();
  }

  return resolveSongUrl(id, quality)
    .then(result => {
      const first = Array.isArray(result) ? result[0] : result;
      if (!first || !first.url) {
        throw new Error(
          first?.message ||
            first?.reason ||
            'Netease URL did not return a playable URL'
        );
      }
      return {
        data: [
          {
            id: first.id || id,
            url: first.url,
            br: first.br || first.bitrate || first.bitRate || 0,
            level: first.level || quality,
            type: first.type || first.encodeType || '',
            size: first.size || 0,
            freeTrialInfo: first.freeTrialInfo || null,
          },
        ],
      };
    })
    .catch(error => {
      console.warn(
        `Netease URL parse failed, falling back to native /song/url: ${
          error?.message || error
        }`
      );
      return fetchNativeSongUrl();
    });
}

/**
 * 鑾峰彇姝屾洸璇︽儏
 * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 浼犲叆闊充箰 id(鏀寔澶氫釜 id, 鐢?, 闅斿紑), 鍙幏寰楁瓕鏇茶鎯?娉ㄦ剰:姝屾洸灏侀潰鐜板湪闇€瑕侀€氳繃涓撹緫鍐呭鎺ュ彛鑾峰彇)
 * @param {string} ids - 闊充箰 id, 渚嬪 ids=405998841,33894312
 */
const detailRequests = new Map();
const lyricRequests = new Map();
const wordLyricRequests = new Map();

export function getWordLyric(id) {
  const key = Number(id);
  if (!wordLyricRequests.has(key)) {
    const pending = request({ url: '/lyric/new', method: 'get', params: { id: key } });
    wordLyricRequests.set(key, pending.finally(() => wordLyricRequests.delete(key)));
  }
  return wordLyricRequests.get(key);
}

function refreshCached(requests, key, readCache, fetchLatest) {
  let current = requests.get(key);
  if (!current) {
    current = fetchLatest().finally(() => requests.delete(key));
    requests.set(key, current);
  }
  // The refresh is deliberately started while reading IndexedDB, but never left unhandled.
  current.catch(error => console.debug('Metadata refresh unavailable:', error.name));
  return readCache().catch(error => {
    console.debug('Metadata cache unavailable:', error.name);
    return undefined;
  }).then(cached => cached ?? current);
}

export function getTrackDetail(ids) {
  const fetchLatest = () => {
    return request({
      url: '/song/detail',
      method: 'get',
      params: {
        ids,
      },
    }).then(data => {
      cacheTrackDetails(data.songs, data.privileges);
      data.songs = mapTrackPlayableStatus(data.songs, data.privileges);
      return data;
    });
  };
  const key = String(ids);
  const readCache = async () => {
    const result = await getTrackDetailFromCache(key.split(','));
    if (result) result.songs = mapTrackPlayableStatus(result.songs, result.privileges);
    return result;
  };
  return refreshCached(detailRequests, key, readCache, fetchLatest);
}

/**
 * 鑾峰彇姝岃瘝
 * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 浼犲叆闊充箰 id 鍙幏寰楀搴旈煶涔愮殑姝岃瘝 ( 涓嶉渶瑕佺櫥褰?)
 * @param {number} id - 闊充箰 id
 */
export function getLyric(id) {
  const fetchLatest = () => {
    return request({
      url: '/lyric',
      method: 'get',
      params: {
        id,
      },
    }).then(result => {
      cacheLyric(id, result);
      return result;
    });
  };

  return refreshCached(lyricRequests, Number(id), () => getLyricFromCache(id), fetchLatest);
}

/**
 * 鑾峰彇浜戠洏姝屾洸鍐呭祵姝岃瘝 * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 浼犲叆闊充箰 id 鍙幏寰椾簯鐩樻瓕鏇茬殑鍐呭祵姝岃瘝
 * @param {number} songId - 闊充箰 id
 * @param {number} userId - 鐢ㄦ埛 id
 */
export function getCloudLyric(songId, userId) {
  const fetchLatest = () => {
    return request({
      url: '/api',
      method: 'get',
      params: {
        uri: `/api/cloud/lyric/get`,
        data: {
          songId,
          userId,
          lv: '-1',
          kv: '-1',
        },
        crypto: 'eapi',
      },
    }).then(result => {
      cacheLyric(songId, result);
      return result;
    });
  };

  fetchLatest();

  return getLyricFromCache(songId).then(result => {
    return result ?? fetchLatest();
  });
}

/**
 * 鏂版瓕閫熼€? * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 鍙幏鍙栨柊姝岄€熼€? * @param {number} type - 鍦板尯绫诲瀷 id, 瀵瑰簲浠ヤ笅: 鍏ㄩ儴:0 鍗庤:7 娆х編:96 鏃ユ湰:8 闊╁浗:16
 */
export function topSong(type) {
  return request({
    url: '/top/song',
    method: 'get',
    params: {
      type,
    },
  });
}

/**
 * 鍠滄闊充箰
 * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 浼犲叆闊充箰 id, 鍙枩娆㈣闊充箰
 * - id - 姝屾洸 id
 * - like - 榛樿涓?true 鍗冲枩娆?, 鑻ヤ紶 false, 鍒欏彇娑堝枩娆? * @param {Object} params
 * @param {number} params.id
 * @param {boolean=} [params.like]
 */
export function likeATrack(params) {
  params.timestamp = new Date().getTime();
  return request({
    url: '/like',
    method: 'get',
    params,
  });
}

/**
 * 鍚瓕鎵撳崱
 * 璇存槑 : 璋冪敤姝ゆ帴鍙?, 浼犲叆闊充箰 id, 鏉ユ簮 id锛屾瓕鏇叉椂闂?time锛屾洿鏂板惉姝屾帓琛屾暟鎹? * - id - 姝屾洸 id
 * - sourceid - 姝屽崟鎴栦笓杈?id
 * - time - 姝屾洸鎾斁鏃堕棿,鍗曚綅涓虹
 * @param {Object} params
 * @param {number} params.id
 * @param {number} params.sourceid
 * @param {number=} params.time
 */
export function scrobble(params) {
  params.timestamp = new Date().getTime();
  return request({
    url: '/scrobble',
    method: 'get',
    params,
  });
}
