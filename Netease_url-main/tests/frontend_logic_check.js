function extractLinks(text) {
    const matches = String(text || '').match(/https?:\/\/\S+/g);
    return matches ? matches[0] : '';
}

function checkValidLink(link) {
    return link.indexOf('http') !== -1 &&
        (link.indexOf('music.163.com') !== -1 || link.indexOf('163cn.tv') !== -1);
}

function looksLikeSongInput(text) {
    const value = String(text || '').trim();
    return /^\d+$/.test(value) || checkValidLink(extractLinks(value) || value);
}

function extractAndCheckId(text) {
    const link = extractLinks(text);
    if (checkValidLink(link)) {
        return link;
    }
    const ids = String(text || '').match(/\b\d+\b/g);
    return ids && ids.length > 0 ? ids[0] : '';
}

function parseEntityId(value, type) {
    const text = String(value || '').trim();
    const link = extractLinks(text) || text;
    const normalized = link.replace('/#/', '/');
    const regex = new RegExp(type + '\\?id=(\\d+)');
    const idMatch = normalized.match(regex) || normalized.match(/[?&]id=(\d+)/);
    if (idMatch) {
        return idMatch[1];
    }
    return extractAndCheckId(text) || text;
}

function lrctrim(lyrics) {
    const lines = String(lyrics || '').split('\n');
    const data = [];
    lines.forEach((line, index) => {
        const matches = line.match(/\[(\d{2}):(\d{2}[\.:]?\d*)]/);
        if (matches) {
            const minutes = parseInt(matches[1], 10);
            const seconds = parseFloat(matches[2].replace(':', '.')) || 0;
            const timestamp = minutes * 60000 + seconds * 1000;
            const text = line.replace(/\[\d{2}:\d{2}[\.:]?\d*\]/g, '').replace(/\s\s+/g, ' ').trim();
            data.push([timestamp, index, text]);
        }
    });
    data.sort((a, b) => a[0] - b[0]);
    return data;
}

function getErrorMessage(data, fallback) {
    let message = fallback || '请求失败，请重试';
    if (data && data.message) {
        message = data.message;
    } else if (data && data.data && data.data.msg) {
        message = data.data.msg;
    }
    if (data && data.diagnostics_hint) {
        message += `。${data.diagnostics_hint}`;
    }
    if (data && data.error_code) {
        message += `（${data.error_code}）`;
    }
    return message;
}

function summarizeNetworkDiagnostics(info) {
    const probes = info.probes || [];
    const failed = probes.filter(function(item) { return !item.reachable; });
    if (info.reachable) {
        return '网易云接口可连接';
    }
    const failedHosts = failed.map(function(item) { return item.host; }).join('、') || '网易云接口';
    const blockedText = info.network_blocked ? '当前 Python 出网被系统拦截' : '网易云接口暂不可达';
    return `${blockedText}：${failedHosts}`;
}

function summarizeMemberVerify(info) {
    const song = info.song || {};
    const title = song.name ? `${song.name}${song.artists ? ' - ' + song.artists : ''}` : `歌曲 ${info.song_id || ''}`;
    if (info.resolved) {
        const qualityText = info.quality_downgraded ? '已降级' : '可解析';
        let text = `${title} ${qualityText}：${info.api_level || info.level || '-'} / ${info.type || '-'} / ${info.size_formatted || '-'}`;
        if (info.quality_warning) {
            text += `；${info.quality_warning}`;
        }
        if (info.download && info.download.success) {
            text += `；已下载到 ${info.download.file_path}`;
        }
        return text;
    }
    const reason = info.failure_summary || info.message || '当前歌曲未返回播放链接';
    return `${title}：${reason}`;
}
const fs = require('fs');
const html = fs.readFileSync('templates/index.html', 'utf8');
const inlineScripts = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map((match) => match[1]);
for (const [index, code] of inlineScripts.entries()) {
    try {
        new Function(code);
    } catch (error) {
        throw new Error(`Inline script ${index + 1} has invalid JavaScript: ${error.message}`);
    }
}
for (const copy of ['id="parse-btn"', 'id="member-area"', 'id="qr-login-btn"', 'id="song_url"', 'id="download-btn"', 'id="mini-player"', 'id="player-fullscreen"', 'id="fullscreen-play-toggle-btn"']) {
    if (!html.includes(copy)) {
        throw new Error(`Core UI hook is missing: ${copy}`);
    }
}
if (html.includes('data-mode="roaming"') || html.includes('漫游')) {
    throw new Error('Roaming discovery mode should be removed from the live UI');
}
if (!html.includes('id="recommend-result"') ||
    !html.includes('id="featured-result"') ||
    !html.includes('id="home-recommend-page"') ||
    !html.includes('id="home-featured-page"') ||
    !html.includes("const homeModes = new Set(['home', 'featured'])") ||
    !html.includes("featured: '#featured-result'")) {
    throw new Error('Discover recommendation and featured pages are not independently routed');
}
if (html.includes('data-mode="follow"') ||
    html.includes('<option value="follow">') ||
    html.includes('id="follow-area"') ||
    html.includes('id="follow-result"') ||
    html.includes('id="home-follow-page"') ||
    html.includes("follow: '#follow-result'")) {
    throw new Error('Follow page entry points should be removed from the live UI');
}
if (!html.includes('function renderRecommendPage(payload)') ||
    !html.includes('function renderFeaturedPage(payload)') ||
    !html.includes('homeHydrationText(payload)') ||
    !html.includes('home-track-list')) {
    throw new Error('Discover pages are not using the optimized NetEase-inspired independent layouts');
}
if (!html.includes('function renderArtistPage(payload)') || !html.includes("url: '/api/artist/feed'")) {
    throw new Error('Artist dynamic space should remain available after removing the Follow page');
}
if (!/ready\(handler\)\s*{/.test(html) || !html.includes('$(document).ready(function()')) {
    throw new Error('MiniQuery ready implementation is missing; page controls will not bind');
}
if (!html.includes("$('.nav-item').on('click'") || !html.includes("$('#parse-btn').on('click'")) {
    throw new Error('Expected navigation and parse click bindings are missing');
}
if (!html.includes('data-mode="library"') || !html.includes('id="library-area"') || !html.includes('id="library-playlists-btn"')) {
    throw new Error('Library mode entry points are missing');
}
if (!html.includes("$('#library-playlists-btn').on('click'") ||
    !html.includes("$('#user-playlists-btn').trigger('click')") ||
    !html.includes("$('#library-account-btn').on('click'") ||
    !html.includes("$('#library-now-btn').on('click'") ||
    !html.includes("$('#library-recent-play-btn').on('click'") ||
    !html.includes("$('#library-clear-recent-btn').on('click'")) {
    throw new Error('Library mode is not wired to playlists, account, and now-playing flows');
}
if (!html.includes('function updateLibraryState()') ||
    !html.includes('updateLibraryState();') ||
    !html.includes('function getRecentPlays()') ||
    !html.includes('function rememberRecentPlay(songData)') ||
    !html.includes('function renderRecentPlays()') ||
    !html.includes('recentTrackLimit = 20') ||
    !html.includes('window.localStorage.setItem(recentStorageKey') ||
    !html.includes('rememberRecentPlay(songData);')) {
    throw new Error('Library mode does not reflect current playback state');
}
if (!html.includes(':focus-visible') || !html.includes('outline-offset')) {
    throw new Error('Keyboard focus-visible styling is missing');
}
if (/id="top-(?:prev|play|next|repeat)-btn"/.test(html)) {
    throw new Error('Top transport controls should not be present in the search-only topbar');
}
if (!html.includes('id="fullscreen-prev-btn"') || !html.includes('id="fullscreen-play-toggle-btn"') ||
    !html.includes('id="fullscreen-next-btn"') ||
    !html.includes("$('#fullscreen-prev-btn').on('click'") ||
    !html.includes("$('#fullscreen-play-toggle-btn').on('click'") ||
    !html.includes("$('#fullscreen-next-btn').on('click'")) {
    throw new Error('Fullscreen previous/play/next controls are not wired');
}
if (!html.includes('let playQueue = []') ||
    !html.includes('let currentQueueIndex = -1') ||
    !html.includes("let repeatMode = 'off'") ||
    !html.includes('function setPlayQueue(songs, selectedId)') ||
    !html.includes('function appendToPlayQueue(song)') ||
    !html.includes('function removeFromPlayQueue(index)') ||
    !html.includes('function clearPlayQueue()') ||
    !html.includes('function renderQueue()') ||
    !html.includes('function queueRow(song, index)') ||
    !html.includes('function playQueuedSong(direction, options)') ||
    !html.includes('function playTrackCollection(songs, label)')) {
    throw new Error('In-memory playback queue is missing');
}
if (!html.includes('id="queue-list"') ||
    !html.includes('id="queue-count"') ||
    !html.includes('id="queue-clear-btn"') ||
    !html.includes("$(document).on('click', '.queue-song'") ||
    !html.includes("$('#song_ids').val(song.id)") ||
    !html.includes("$('#parse-btn').trigger('click')")) {
    throw new Error('Visible playback queue is not wired to the parse/play flow');
}
if (!html.includes("remove: '<svg") ||
    !html.includes('class="icon-btn queue-remove-song"') ||
    !html.includes("$(document).on('click', '.queue-remove-song'") ||
    !html.includes("$('#queue-clear-btn').on('click'") ||
    !html.includes('removeFromPlayQueue(Number($(this).data') ||
    !html.includes('playQueue.splice(index, 1)') ||
    !html.includes('播放队列已清空')) {
    throw new Error('Visible playback queue cannot remove tracks or clear the queue locally');
}
if (!html.includes("addQueue: '<svg") ||
    !html.includes('class="icon-btn queue-add-song"') ||
    !html.includes("$(document).on('click', '.queue-add-song'") ||
    !html.includes('appendToPlayQueue({') ||
    !html.includes('playQueue.push(normalized)') ||
    !html.includes('歌曲已在播放队列')) {
    throw new Error('Track rows cannot append songs to the visible queue without starting playback');
}
if (!html.includes('.track-row.is-active') ||
    !html.includes("index === currentQueueIndex ? ' is-active' : ''") ||
    !html.includes('renderQueue();')) {
    throw new Error('Visible playback queue does not highlight and refresh the current item');
}
if (!html.includes('setPlayQueue(data.data, currentSongData && currentSongData.id)') ||
    !html.includes('setPlayQueue(currentPlaylistTracks, currentSongData && currentSongData.id)') ||
    !html.includes('setPlayQueue(currentAlbumTracks, currentSongData && currentSongData.id)')) {
    throw new Error('Search, playlist, and album results are not connected to the playback queue');
}
if (!html.includes('id="search-play-all-btn"') ||
    !html.includes('id="playlist-play-all-btn"') ||
    !html.includes('id="album-play-all-btn"') ||
    !html.includes("playTrackCollection(currentSearchTracks, '搜索结果')") ||
    !html.includes("playTrackCollection(currentPlaylistTracks, '歌单')") ||
    !html.includes("playTrackCollection(currentAlbumTracks, '专辑')") ||
    !html.includes('currentSearchTracks = data.data') ||
    !html.includes('currentSearchTracks = songs')) {
    throw new Error('Collection play-all controls are not wired to the playback queue');
}
if (!html.includes("navigator.mediaSession.setActionHandler('previoustrack'") ||
    !html.includes("navigator.mediaSession.setActionHandler('nexttrack'")) {
    throw new Error('Media Session previous/next controls are not wired to the playback queue');
}
if (!html.includes('function updateRepeatButton()') ||
    !html.includes('function cycleRepeatMode()') ||
    !html.includes('function replayCurrentTrack()') ||
    !html.includes('function handlePlaybackEnded()') ||
    !html.includes("playQueuedSong(1, { wrap: repeatMode === 'all' })") ||
    !html.includes("$('#aplayer').on('local-player-ended'") ||
    !html.includes('handlePlaybackEnded();') ||
    !html.includes("repeatMode === 'off' ? 'all'") ||
    !html.includes("repeatMode === 'one' && replayCurrentTrack()")) {
    throw new Error('Repeat playback mode is not wired to local playback ending');
}
if (!html.includes('function playerIcon(name)') ||
    !html.includes("window.playerIcon = playerIcon") ||
    !html.includes("previous: '<svg") ||
    !html.includes("play: '<svg") ||
    !html.includes("pause: '<svg") ||
    !html.includes("next: '<svg") ||
    !html.includes("playerIcon(this.audio.paused ? 'play' : 'pause')")) {
    throw new Error('Playback controls must use SVG icons instead of text placeholders');
}
const fullscreenTransportMarkup = (html.match(/<div class="fullscreen-transport">([\s\S]*?)<\/div>\s*<div class="fullscreen-progress"/) || [])[1] || '';
if (!/<button[^>]*id="fullscreen-prev-btn"[^>]*[\s\S]*?>\s*<svg[\s\S]*?<\/svg>\s*<\/button>/.test(fullscreenTransportMarkup) ||
    !/<button[^>]*id="fullscreen-play-toggle-btn"[^>]*[\s\S]*?>\s*<svg[\s\S]*?<\/svg>\s*<\/button>/.test(fullscreenTransportMarkup) ||
    !/<button[^>]*id="fullscreen-next-btn"[^>]*[\s\S]*?>\s*<svg[\s\S]*?<\/svg>\s*<\/button>/.test(fullscreenTransportMarkup)) {
    throw new Error('Fullscreen previous/play/next controls must render inline SVG icons, not character placeholders');
}
const localPlayMarkup = (html.match(/<button class="local-play-btn"[\s\S]*?<\/button>/) || [])[0] || '';
if (!/\$\{playerIcon\('play'\)\}/.test(localPlayMarkup)) {
    throw new Error('Local play/pause control must render an SVG icon, not a character placeholder');
}
if (html.includes(".text(playing ? '||' : '>')") ||
    html.includes("html(playing ? '||' : '>')") ||
    html.includes('this.playButton.textContent = this.audio.paused') ||
    /playButton\.innerHTML\s*=\s*['"`][^'"`<]*(?:>|&gt;|\|\|)/.test(html)) {
    throw new Error('Playback state must update SVG markup instead of text placeholders');
}
if (!html.includes('local-player-progress') ||
    !html.includes('class="local-seek"') ||
    !html.includes("this.seek.style.setProperty('--progress-value'") ||
    !html.includes('local-player-state')) {
    throw new Error('Local player capsule progress or state event support is missing');
}
if (html.includes('class="local-volume"') ||
    html.includes('class="local-current"') ||
    html.includes('class="local-duration"') ||
    html.includes('id="fullscreen-time"')) {
    throw new Error('Player progress must be a single capsule bar without visible time or volume controls');
}
if (!html.includes("new CustomEvent('local-player-ended'") ||
    !html.includes("$('#aplayer').on('local-player-ended'") ||
    !html.includes('playQueuedSong(1);')) {
    throw new Error('Playback ended event is not wired to auto-advance the queue');
}
if (!html.includes('id="mini-player"') || !html.includes('id="player-fullscreen"') ||
    !html.includes('id="now-art-wrap" role="button" tabindex="0" aria-label="打开全屏播放"') ||
    !html.includes("$('#now-art-wrap').on('click'")) {
    throw new Error('Two-state player shell is missing');
}
if (!html.includes('function renderSyncedLyrics(lyrics)') ||
    !html.includes('function syncLyricHighlight(currentTime') ||
    !/scrollIntoView\(\{\s*block:\s*'center',\s*behavior:\s*'smooth'\s*\}\)/.test(html)) {
    throw new Error('Fullscreen synced lyrics highlighting and scrolling are missing');
}
if (!html.includes('id="fullscreen-progress" role="slider"') ||
    !html.includes('function seekPlayerTo(seconds, options)') ||
    !html.includes("$('#fullscreen-progress').on('pointerdown'") ||
    !html.includes("$('#fullscreen-progress').on('keydown'")) {
    throw new Error('Fullscreen progress seek interaction is missing');
}
if (!html.includes('transition: width 0.22s cubic-bezier') ||
    !/\.fullscreen-player\s*\{[\s\S]*visibility:\s*hidden;[\s\S]*pointer-events:\s*none;[\s\S]*cubic-bezier\(0\.16,\s*1,\s*0\.3,\s*1\)/.test(html) ||
    !/\.fullscreen-player\.active\s*\{[\s\S]*visibility:\s*visible;[\s\S]*pointer-events:\s*auto;/.test(html)) {
    throw new Error('Fullscreen/default transition animation is missing');
}
if (!html.includes('function playParsedSong()') ||
    !html.includes('playParsedSong();') ||
    !html.includes('function syncPlayerArtwork(songData)') ||
    !html.includes('class="local-player-art"')) {
    throw new Error('Autoplay after parse or shared player artwork sync is missing');
}
if (!html.includes('function findCenteredLyricIndex()') ||
    !html.includes('function scheduleLyricScrollSeek()') ||
    !html.includes("$('#lyric')") ||
    !html.includes("seekToLyricIndex(index, { skipScroll: true })") ||
    !html.includes('!isUserScrollingLyrics')) {
    throw new Error('Fullscreen lyric scroll-to-seek interaction is missing');
}
if (html.includes('当前未播放') || html.includes('等待选择曲目') || html.includes('<h3>歌词</h3>') || html.includes('还没有歌词。')) {
    throw new Error('Old right-side idle player or standalone lyric placeholder copy is still present');
}
if (!html.includes('function updateMediaSession(songData)') || !html.includes('navigator.mediaSession.setActionHandler') || !html.includes('setMediaSessionState(detail.playing)')) {
    throw new Error('Media Session playback integration is missing');
}
if (!html.includes('暂无可播放音频链接') || !html.includes('setTopPlayerState(Boolean(songData.url), false)')) {
    throw new Error('Local player unavailable state is not handled');
}
if (!html.includes('id="song-url-note"') || !html.includes('songData.url_failure_summary') || !html.includes("addClass(songData.url ? 'ready' : 'limited')")) {
    throw new Error('Now-playing card does not persist parse URL success or high-quality failure state');
}
if (!html.includes('songData.quality_downgraded') || !html.includes('歌曲已解析，但音质低于请求')) {
    throw new Error('Now-playing card does not expose parse quality downgrade state');
}
if (!html.includes('id="show-comments-btn"') ||
    !html.includes('id="comments-result"') ||
    !html.includes('id="comments-more-btn"') ||
    !html.includes('function renderSongComments(data, append)') ||
    !html.includes('function loadSongComments(pageNo, append, buttonSelector)') ||
    !html.includes("url: '/api/getcomments'") ||
    !html.includes('function commentRow(comment, label)') ||
    !html.includes('currentCommentsPage + 1') ||
    !html.includes('data: { id: currentSongData.id, pageNo: targetPage, pageSize: 20 }')) {
    throw new Error('Song comments are not wired into the player workflow');
}
if (!html.includes('id="show-wiki-btn"') ||
    !html.includes('id="wiki-result"') ||
    !html.includes('function renderSongWiki(data)') ||
    !html.includes('function formatPublishDate(value)') ||
    !html.includes("url: '/api/song/wiki'") ||
    !html.includes('function wikiRow(label, value, detail)')) {
    throw new Error('Song wiki metadata is not wired into the player workflow');
}
if (!html.includes('data-mode="toplist"') || !html.includes('id="toplist-btn"') || !html.includes('id="toplist-result"')) {
    throw new Error('Toplist navigation, action, or result panel is missing');
}
if (!html.includes("$('#toplist-btn').on('click'") || !html.includes("url: '/Toplist'") || !html.includes("'.open-toplist'")) {
    throw new Error('Toplist frontend behavior is not wired');
}
if (!html.includes('id="search_type"') ||
    !html.includes('<option value="100">歌手</option>') ||
    !html.includes('function collectionSearchRow(item, index, searchType)') ||
    !html.includes('function searchTypeLabel(searchType)') ||
    !html.includes("'.open-artist-search'") ||
    !html.includes("url: '/ArtistSongs'") ||
    !html.includes("$('#search-result h2').text(`${artist.name || artistName || '歌手'} · 热门歌曲`)") ||
    !html.includes("data: { keyword: keywords, limit: limit, type: searchType }") ||
    !html.includes("searchType === '1' ? trackRow(item, index) : collectionSearchRow(item, index, searchType)")) {
    throw new Error('Search UI must support song, album, artist, and playlist result types');
}
if (!html.includes('id="user-playlists-btn"') || !html.includes('id="user-playlists-result"') || !html.includes('function userPlaylistRow(list, index)')) {
    throw new Error('Current-account playlist browser UI is missing');
}
if (!html.includes("url: '/api/user/playlist'") || !html.includes("'.open-user-playlist'") || !html.includes("$('#playlist-btn').trigger('click')")) {
    throw new Error('Current-account playlist browser is not wired to the playlist detail flow');
}
if (!html.includes('function uiIcon(name)') || !html.includes("uiIcon('album')") || !html.includes("uiIcon('download')") || !html.includes('.icon-btn svg')) {
    throw new Error('Track row action buttons should render stable inline SVG icons');
}
if (!html.includes("'.open-album'") || !html.includes("$('#album_id').val(albumId)") || !html.includes("$('#album-btn').trigger('click')")) {
    throw new Error('Search result album navigation is not wired to the album detail flow');
}
[
    'id="album-official-hero"',
    'function loadOfficialAlbumHero(albumId)',
    "url: '/api/album/official-intro'",
    'id="album-refresh-btn"',
    'id="album-description-toggle"',
    "loadOfficialAlbumHero();",
].forEach((text) => {
    if (html.includes(text)) {
        throw new Error(`Home album intro card should be removed from the frontend: ${text}`);
    }
});
if (!/\.music-shell\s*\{[\s\S]*-webkit-app-region:\s*no-drag;/.test(html) ||
    !/\.main\s*\{[\s\S]*-webkit-app-region:\s*no-drag;/.test(html) ||
    !/\.window-drag-strip\s*\{[\s\S]*right:\s*160px;[\s\S]*-webkit-app-region:\s*drag;/.test(html) ||
    !/\.fullscreen-close\s*\{[\s\S]*left:\s*24px;[\s\S]*-webkit-app-region:\s*no-drag;/.test(html)) {
    throw new Error('Frameless window drag regions or fullscreen close placement are not configured');
}
if (!html.includes('id="qr-open-app-link"') || !html.includes('function setQrAppLink(appQrUrl)')) {
    throw new Error('QR login NetEase app deep-link control is missing');
}
if (!html.includes('setQrAppLink(data.data.app_qr_url)') || !html.includes("$('#qr-open-app-link').attr('href', url).removeClass('d-none')")) {
    throw new Error('QR login app deep-link is not wired to the backend app_qr_url');
}
if (!html.includes('id="qr-web-link"') || !html.includes('function setQrWebLink(qrUrl)') || !html.includes('renderQrImage(data.data.qr_image, data.data.qr_url, data.data.qr_image_url)')) {
    throw new Error('QR login visible image fallback and web login link are missing');
}
if (!html.includes('String(qrImage || qrImageUrl || \'\').trim()') ||
    !html.includes('id="qr-image" src="" alt="网易云扫码登录二维码" style="display: none;"') ||
    !html.includes(".data('fallback-src', String(qrImageUrl || '').trim())") ||
    !html.includes(".css('display', 'block')") ||
    !html.includes("$(this).data('fallback-used', true).attr('src', fallbackSrc).css('display', 'block').show()")) {
    throw new Error('QR login must render the backend data URL first and fall back to the image endpoint only if needed');
}
if (!html.includes("$('#qr-image').on('error'") || !html.includes('二维码图片加载失败')) {
    throw new Error('QR login image load failure is not surfaced');
}
if (!html.includes('currentQrProvider') || !html.includes('qr_provider: currentQrProvider') || !html.includes('data.data.qr_provider')) {
    throw new Error('QR login provider is not preserved between QR creation and status polling');
}
if (!html.includes('rememberDownloadedObjectUrl(url)') || !html.includes('downloadedObjectUrl')) {
    throw new Error('Downloaded audio blob URL is not retained for player preview');
}
if (!html.includes("xhr.getResponseHeader('X-Download-Local-Path')") || !html.includes('已保存到 ${localPath}')) {
    throw new Error('Download completion does not expose the backend local save path');
}
if (!html.includes('id="show-downloaded-file-btn"') || !html.includes('lastDownloadedLocalPath')) {
    throw new Error('Downloaded file reveal control is missing');
}
if (!html.includes('window.neteaseDesktop.showItemInFolder(lastDownloadedLocalPath)')) {
    throw new Error('Downloaded file reveal control is not wired to Electron');
}
if (!html.includes('id="window-minimize-btn"') ||
    !html.includes('id="window-fullscreen-btn"') ||
    !html.includes('id="window-close-btn"') ||
    !html.includes('function invokeDesktopWindowAction(event, actionName, fallback)') ||
    !html.includes('function bindWindowControlButton(buttonId, actionName, fallback)') ||
    !html.includes("window.invokeDesktopWindowAction = invokeDesktopWindowAction") ||
    !html.includes("window.bindWindowControlButton = bindWindowControlButton") ||
    !html.includes("window.bindPrimaryWindowControls = function bindPrimaryWindowControls()") ||
    !html.includes("button.dataset.windowControlBound = 'true'") ||
    !html.includes("button.dataset.windowControlAction = actionName") ||
    !html.includes("button.addEventListener('click', function(event)") ||
    !html.includes("button.addEventListener('keydown', function(event)") ||
    !html.includes("stopWindowControlEvent(event)") ||
    !html.includes("bindWindowControlButton('window-minimize-btn', WINDOW_CONTROL_ACTIONS.minimize)") ||
    !html.includes("bindWindowControlButton('window-fullscreen-btn', WINDOW_CONTROL_ACTIONS.fullscreen)") ||
    !html.includes("bindWindowControlButton('window-close-btn', WINDOW_CONTROL_ACTIONS.close") ||
    !html.includes("window.bindPrimaryWindowControls();") ||
    !html.includes("window.neteaseDesktop.onFullscreenChanged(syncFullscreenControlLabel)") ||
    !html.includes('event.stopPropagation()')) {
    throw new Error('Frameless window controls are not wired to Electron');
}
if (/button\.addEventListener\('pointerdown'[\s\S]{0,260}invokeDesktopWindowAction/.test(html) ||
    /button\.addEventListener\('mousedown'[\s\S]{0,260}invokeDesktopWindowAction/.test(html)) {
    throw new Error('Window controls must not invoke actions on pointerdown or mousedown');
}
if (!html.includes('id="member-verify-download-btn"') || !html.includes('verifyMemberCookie(false, true)')) {
    throw new Error('Member parse+download verification control is missing');
}
if (!html.includes('id="member-acceptance-btn"') || !html.includes("url: '/api/member-cookie/acceptance'") || !html.includes('function renderMemberAcceptance(data)') || !html.includes('summary.current_session_complete')) {
    throw new Error('Member current-account acceptance control is missing');
}
if (!html.includes('data.diagnostics || {}') || !html.includes('data.next_actions || []') || !html.includes('acceptance-diagnostics') || !html.includes('acceptance-actions')) {
    throw new Error('Member current-account acceptance diagnostics and next actions are not surfaced');
}
if (!html.includes('data.report || {}') || !html.includes('setDownloadedFilePath(report.file_path ||') || !html.includes('报告 ${report.filename}')) {
    throw new Error('Member current-account acceptance report is not surfaced');
}
if (!html.includes('id="member-clear-cookie-btn"') || !html.includes("method: 'DELETE'") || !html.includes("url: '/api/member-cookie'")) {
    throw new Error('Member cookie clear/relogin control is missing');
}
if (!html.includes('id="cookie-login-btn"') ||
    !html.includes('function saveMemberAccount(button, requireCookie)') ||
    !html.includes('saveMemberAccount(this, true)') ||
    !html.includes('payload.verify_parse = true') ||
    !html.includes("payload.song_id = $('#verify_song_id').val().trim() || '33894312'") ||
    !html.includes("payload.level = $('#verify_level').val() || 'lossless'") ||
    !html.includes('payload.fallback_song_ids =') ||
    !html.includes('payload.download = shouldAutoDownloadVerify()') ||
    !html.includes('renderMemberVerify(data.data.verification)')) {
    throw new Error('Manual NetEase cookie login is not exposed as a first-class login method');
}
if (!html.includes('id="browser-cookie-login-btn"') ||
    !html.includes('function browserCookieLogin(button)') ||
    !html.includes('bridge.neteaseWebLogin') ||
    !html.includes('内嵌网页登录成功') ||
    !html.includes("url: '/api/member-cookie/browser-login'") ||
    !html.includes('verify_parse: true') ||
    !html.includes('fallback_song_ids: fallbackSongIds') ||
    !html.includes('browserCookieLogin(this)')) {
    throw new Error('Temporary browser Cookie login is not exposed or wired to post-login verification');
}
if (!html.includes('id="candidate-scan-btn"') || !html.includes("url: '/api/member-cookie/scan-candidates'") || !html.includes('function renderCandidateScan(data)')) {
    throw new Error('Member high-quality candidate scan is not wired');
}
if (!html.includes('class="secondary-action download-candidate"') || !html.includes("$(document).on('click', '.download-candidate'") || !html.includes("$('#download_quality').val(level)")) {
    throw new Error('Satisfied member candidates cannot be sent to the strict download flow');
}
if (!html.includes('id="playlist-batch-download-btn"') || !html.includes('id="album-batch-download-btn"') || !html.includes('id="candidate-batch-download-btn"')) {
    throw new Error('Batch save controls are missing from playlist, album, or candidate views');
}
if (!html.includes('function runBatchDownload(label, ids, quality, buttonSelector, stateSelector)') || !html.includes("url: '/api/batch-download'")) {
    throw new Error('Batch save controls are not wired to /api/batch-download');
}
if (!html.includes('const batchLimit = 20') || !html.includes('uniqueIds.slice(0, batchLimit)')) {
    throw new Error('Batch save frontend does not respect the backend batch limit');
}
if (!html.includes('currentPlaylistTracks') || !html.includes('currentAlbumTracks') || !html.includes('currentCandidateDownloadIds')) {
    throw new Error('Batch save source state is not tracked');
}
if (!html.includes('renderBatchDownloadSummary') || !html.includes('downloaded_count') || !html.includes('downgraded_count')) {
    throw new Error('Batch save result summary is not surfaced');
}
if (!html.includes('function renderRuntimeStatus(runtime)') || !html.includes('data.data.runtime')) {
    throw new Error('Runtime resource status handling is missing');
}
if (!html.includes('function sizedCoverUrl(url, size)') ||
    !html.includes('function songCoverUrl(songData, size)') ||
    !html.includes('songData.pic || songData.picUrl || songData.coverImgUrl || songData.pic_url') ||
    !html.includes("sizedCoverUrl(song.picUrl || '', 96)") ||
    !html.includes('songCoverUrl(songData, 160)') ||
    !html.includes('songCoverUrl(songData, 768)')) {
    throw new Error('Cover artwork is not size-capped for lower bandwidth and memory use');
}
if (!html.includes('<option value="lossless" selected>') || !html.includes("$('#verify_level').val() || 'lossless'")) {
    throw new Error('Member verification should default to lossless quality');
}
if (!html.includes('function applyQualityProfilesFromInfo(info)') ||
    !html.includes('info.quality_profiles') ||
    !html.includes("$.get('/api/info'") ||
    !html.includes('applyQualityProfilesFromInfo(data.data || {})')) {
    throw new Error('Quality option panels should hydrate from /api/info metadata with a local fallback');
}
const verifySelectMarkup = (html.match(/<select id="verify_level" class="form-select">([\s\S]*?)<\/select>/) || [])[1] || '';
for (const level of ['sky', 'jyeffect', 'jymaster', 'dolby', 'vivid']) {
    if (!verifySelectMarkup.includes(`value="${level}"`)) {
        throw new Error(`Member verification quality selector is missing ${level}`);
    }
}
if (!html.includes('download: Boolean(download)') || !html.includes('setDownloadedFilePath(info.download.file_path')) {
    throw new Error('Member parse+download verification is not wired to the backend or local file reveal');
}
if (!html.includes('info.failure_summary') || !html.includes('data.data.url_failure_summary')) {
    throw new Error('High-quality parse failure summary is not surfaced in the frontend');
}
if (!html.includes('id="qr-auto-download-verify" checked') || !html.includes('function shouldAutoDownloadVerify()')) {
    throw new Error('QR login auto parse+download verification option is missing');
}
if (!html.includes('verifyMemberCookie(true, shouldAutoDownloadVerify())')) {
    throw new Error('QR login success is not wired to the auto parse+download verification option');
}
if (!html.includes('function startQrLoginWait()') || !html.includes("url: '/api/qr-login/wait'") || !html.includes('startQrLoginWait();')) {
    throw new Error('QR login is not wired to backend auto wait-and-write Cookie flow');
}
if (!html.includes('probe_account: false')) {
    throw new Error('QR login frontend must write the returned Cookie before optional account probing can reject it');
}
const downloadPreviewIndex = html.indexOf('rememberDownloadedObjectUrl(url)');
const revokeIndex = html.indexOf('window.URL.revokeObjectURL(url)', downloadPreviewIndex);
if (revokeIndex !== -1) {
    throw new Error('Downloaded audio blob URL is revoked before the player can use it');
}

class MiniQueryReadySmoke {
    ready(handler) {
        if (typeof handler !== 'function') {
            return this;
        }
        handler();
        return this;
    }
}

let readyCalled = false;
const readyReturn = new MiniQueryReadySmoke().ready(function() {
    readyCalled = true;
});
if (!readyCalled || !(readyReturn instanceof MiniQueryReadySmoke)) {
    throw new Error('MiniQuery ready smoke check failed');
}

console.log('frontend logic checks passed');

