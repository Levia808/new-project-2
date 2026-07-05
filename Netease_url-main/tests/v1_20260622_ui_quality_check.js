const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const htmlPath = path.join(root, 'templates', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const electronMainPath = path.join(root, 'electron', 'main.js');
const electronMain = fs.readFileSync(electronMainPath, 'utf8');

function fail(message) {
    console.error(message);
    process.exit(1);
}

function requireText(label, text) {
    if (!html.includes(text)) {
        fail(`${label} is missing: ${text}`);
    }
}

function requirePattern(label, pattern) {
    if (!pattern.test(html)) {
        fail(`${label} is missing`);
    }
}

function forbidPattern(label, pattern) {
    const match = html.match(pattern);
    if (match) {
        fail(`${label} should not be present: ${match[0]}`);
    }
}

function requireElectronPattern(label, pattern) {
    if (!pattern.test(electronMain)) {
        fail(`${label} is missing`);
    }
}

function forbidElectronPattern(label, pattern) {
    const match = electronMain.match(pattern);
    if (match) {
        fail(`${label} should not be present: ${match[0]}`);
    }
}

requireText('root shell', '<div class="music-shell">');
requireText('sidebar', '<aside class="sidebar">');
requireText('main area', '<main class="main">');
requireText('player pane', '<aside class="player-pane" id="mini-player">');
forbidPattern('roaming discovery nav', /data-mode="roaming"|漫游/);
requirePattern('desktop v35 Apple Music two-column grid', /\.music-shell\s*\{[\s\S]*grid-template-columns:\s*258px\s+minmax\(0,\s*1fr\);/);
requirePattern('desktop compact two-column grid', /@media\s*\(max-width:\s*1180px\)[\s\S]*\.music-shell\s*\{[\s\S]*grid-template-columns:\s*212px\s+minmax\(0,\s*1fr\);/);
requirePattern('player pane inside main content', /<main class="main">[\s\S]*<aside class="player-pane" id="mini-player">[\s\S]*<\/aside>[\s\S]*<\/main>/);
requirePattern('frameless rounded app shell', /\.music-shell\s*\{[\s\S]*width:\s*100vw;[\s\S]*height:\s*100vh;[\s\S]*border-radius:\s*18px;[\s\S]*overflow:\s*hidden;[\s\S]*clip-path:\s*inset\(0 round 18px\);/);
requirePattern('app shell avoids swallowing window controls', /\.music-shell\s*\{[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('transparent root for rounded electron corners', /html,\s*body\s*\{[\s\S]*width:\s*100%;[\s\S]*height:\s*100%;[\s\S]*background:\s*transparent;[\s\S]*overflow:\s*hidden;/);
requirePattern('main pane owns app shell scrolling', /\.main\s*\{[\s\S]*height:\s*100vh;[\s\S]*overflow-y:\s*auto;/);
requirePattern('main pane does not swallow custom window controls', /\.main\s*\{[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('top drag strip uses guarded JS drag area', /\.window-drag-strip\s*\{[\s\S]*left:\s*258px;[\s\S]*width:\s*150px;[\s\S]*height:\s*96px;[\s\S]*z-index:\s*23;[\s\S]*pointer-events:\s*auto;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('window controls escape drag region', /\.window-control\s*\{[\s\S]*pointer-events:\s*auto;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('window controls have hover feedback', /\.window-control:hover\s*\{[\s\S]*transform:\s*translateY\(-2px\);/);
requirePattern('window controls keep top hit target', /\.window-controls\s*\{[\s\S]*z-index:\s*9999;[\s\S]*padding:\s*0;[\s\S]*pointer-events:\s*auto;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('window controls have compact hitbox', /\.window-control\s*\{[\s\S]*width:\s*34px;[\s\S]*height:\s*34px;/);
forbidPattern('fullscreen control label node', /class="control-label"/);
forbidPattern('fullscreen control label styles', /\.window-control \.control-label/);
requirePattern('topbar avoids compact window controls', /\.topbar\s*\{[\s\S]*width:\s*min\(760px,\s*calc\(100%\s*-\s*278px\)\);/);
requirePattern('window control svg does not capture clicks', /\.window-control svg\s*\{[\s\S]*pointer-events:\s*none;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('window controls bind before app shell initialization', /<div class="window-controls"[\s\S]*<\/div>\s*<script>[\s\S]*window\.bindPrimaryWindowControls\s*=\s*function bindPrimaryWindowControls\(\)[\s\S]*window\.bindPrimaryWindowControls\(\);[\s\S]*<\/script>\s*<div class="music-shell">/);
forbidPattern('window controls do not execute on pointerdown', /button\.addEventListener\('pointerdown'[\s\S]{0,260}invokeDesktopWindowAction/);
forbidPattern('window controls do not execute on mousedown', /button\.addEventListener\('mousedown'[\s\S]{0,260}invokeDesktopWindowAction/);
requirePattern('manual window drag starts from capture phase only inside strip', /function isInDragStrip\(event\)[\s\S]*document\.addEventListener\('pointerdown',\s*beginDrag,\s*true\);[\s\S]*document\.addEventListener\('mousedown',\s*beginDrag,\s*true\);/);
requireElectronPattern('desktop window drag keeps original size while moving', /activeWindowDrag\s*=\s*\{[\s\S]*width:\s*bounds\.width,[\s\S]*height:\s*bounds\.height,[\s\S]*mainWindow\.setBounds\(\{[\s\S]*width:\s*activeWindowDrag\.width,[\s\S]*height:\s*activeWindowDrag\.height,/);
forbidElectronPattern('desktop window drag does not use size-mutating setPosition path', /mainWindow\.setPosition\(nextX,\s*nextY/);
requirePattern('topbar is fixed glass search pill', /\.topbar\s*\{[\s\S]*position:\s*sticky;[\s\S]*top:\s*0;[\s\S]*height:\s*52px;[\s\S]*border:\s*0;[\s\S]*border-radius:\s*999px;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('interactive surfaces escape drag', /\.nav-item,\s*[\s\S]*\.panel,\s*[\s\S]*\.player-pane,\s*[\s\S]*\.global-search,\s*[\s\S]*\.main button,\s*[\s\S]*\.main input,\s*[\s\S]*\.main a\s*\{[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('fullscreen close button is top left', /\.fullscreen-close\s*\{[\s\S]*top:\s*22px;[\s\S]*left:\s*24px;[\s\S]*z-index:\s*3;[\s\S]*-webkit-app-region:\s*no-drag;/);
requirePattern('search collapses to centered icon', /\[data-search="collapsed"\]\s*\.topbar\s*\{[\s\S]*width:\s*52px;[\s\S]*max-width:\s*52px;[\s\S]*justify-self:\s*start;[\s\S]*\}\s*\[data-search="collapsed"\]\s*\.global-search\s*\{[\s\S]*justify-content:\s*center;[\s\S]*padding:\s*0;/);
requirePattern('mobile single-column layout', /@media\s*\(max-width:\s*860px\)[\s\S]*\.music-shell\s*\{[\s\S]*display:\s*block;/);
requirePattern('mobile album hero single column', /@media\s*\(max-width:\s*860px\)[\s\S]*\.hero\s*\{[\s\S]*grid-template-columns:\s*1fr;/);
requirePattern('small phone form stack', /@media\s*\(max-width:\s*560px\)[\s\S]*\.form-row\s*\{[\s\S]*grid-template-columns:\s*1fr;/);

[
    'data-mode="library"',
    'data-mode="parse"',
    "setMode('search')",
    'id="search-area"',
    '<option value="playlist">歌单</option>',
    '<option value="album">专辑</option>',
    'data-mode="toplist"',
    'id="song_ids"',
    '<option value="download">保存</option>',
    '<option value="member">账号参数</option>',
    'id="fullscreen-prev-btn"',
    'id="fullscreen-play-toggle-btn"',
    'id="fullscreen-next-btn"',
    'id="fullscreen-progress-bar"',
    'id="library-playlists-btn"',
    'id="library-now-btn"',
    'id="library-account-btn"',
    'id="library-recent-play-btn"',
    'id="library-clear-recent-btn"',
    'id="recent-list"',
    'id="recent-count"',
    'id="queue-list"',
    'id="queue-count"',
    'id="queue-clear-btn"',
    'id="search_type"',
    '<option value="100">歌手</option>',
    'id="download_quality"',
    'id="search-play-all-btn"',
    'id="playlist-play-all-btn"',
    'id="album-play-all-btn"',
    'class="quality-panel" data-quality-target="#level"',
    'class="quality-panel" data-quality-target="#download_quality"',
    'class="quality-panel" data-quality-target="#verify_level"',
    'id="qr-login-btn"',
    'id="qr-web-link"',
    'id="cookie-login-btn"',
    'id="member-verify-download-btn"',
    'id="member-acceptance-btn"',
    'id="member-acceptance-summary"',
    'id="comments-result"',
    'id="comments-more-btn"',
    'id="wiki-result"',
    'id="candidate-scan-btn"',
    'id="playlist-batch-download-btn"',
    'id="album-batch-download-btn"',
    'id="candidate-batch-download-btn"',
    'id="legacy-cookie-import-btn"',
    'download-candidate',
    'id="song-url-note"',
    '<option value="lossless" selected>',
    '<option value="sky">沉浸环绕声</option>',
    '<option value="jyeffect">高清环绕声</option>',
    '<option value="jymaster">超清母带</option>',
    '<option value="dolby">杜比全景声</option>',
    '<option value="vivid">臻音全景声</option>',
    'id="recommend-result"',
    'id="featured-result"',
    'id="home-recommend-page"',
    'id="home-featured-page"',
    'class="home-hero',
    'class="home-track-list"',
    'class="home-follow-post"',
    'id="settings-area"',
    'id="member-area"',
    '/api/homefeed',
    'fallback-cover',
    'data-cover-state="fallback-generated"',
].forEach((text) => requireText('core control', text));

requireText('dynamic audio element', '<audio preload="metadata"');
requireText('local player progress', 'class="local-player-progress"');
requireText('local seek control', 'class="local-seek"');
requireText('local player artwork', 'class="local-player-art"');
requireText('mini player', 'id="mini-player"');
requireText('fullscreen player', 'id="player-fullscreen"');
requireText('fullscreen progress slider', 'id="fullscreen-progress" role="slider"');
requireText('repeat toggle action', 'id="repeat-toggle-btn"');
requireText('center player controls hook', 'id="aplayer" class="player-controls"');
requireText('window controls', 'class="window-controls"');
requireText('lazy track artwork', 'class="track-cover" src="${escapeHtml(sizedCoverUrl(song.picUrl || \'\', 96))}" alt="" loading="lazy" decoding="async"');
requireText('lazy playlist artwork', 'id="playlist-cover" src="" alt="歌单封面" loading="lazy" decoding="async"');
requirePattern('library page shell', /<div id="library-area" class="[^"]*\bmode-page\b[^"]*\bcontrol-area\b[^"]*"/);
requirePattern('settings page shell', /<div id="settings-area" class="[^"]*\bmode-page\b[^"]*\bcontrol-area\b[^"]*"/);
requirePattern('playlist page shell', /<div id="playlist-area" class="[^"]*\bmode-page\b[^"]*\bcontrol-area\b[^"]*"/);
requirePattern('album page shell', /<div id="album-area" class="[^"]*\bmode-page\b[^"]*\bcontrol-area\b[^"]*"/);
requirePattern('download page shell', /<div id="download-area" class="[^"]*\bmode-page\b[^"]*\bcontrol-area\b[^"]*"/);
requireText('member account page shell', 'id="member-area" class="control-area"');
requireText('settings account submenu', 'data-settings-view="account"');
requireText('home page shell', 'id="home-area" class="control-area active"');
[
    'data-mode="follow"',
    '<option value="follow">',
    'id="follow-area"',
    'id="follow-result"',
    'id="home-follow-page"',
    '<span>关注</span>',
].forEach((text) => {
    if (html.includes(text)) {
        fail(`Follow page entry point should be removed: ${text}`);
    }
});
requirePattern('Spotify-style bottom player grid', /\.player-pane\s*\{[\s\S]*bottom:\s*0;[\s\S]*min-height:\s*116px;[\s\S]*grid-template-columns:\s*minmax\(240px,\s*1fr\)\s+minmax\(420px,\s*1\.16fr\)\s+minmax\(240px,\s*1fr\);/);
requirePattern('Spotify-style green player accent', /\.mini-action\.repeat-active\s*\{[\s\S]*color:\s*#1ed760;[\s\S]*background:\s*rgba\(30,\s*215,\s*96,\s*0\.12\);/);
requirePattern('fullscreen playback capsule bar', /\.fullscreen-playback\s*\{[\s\S]*bottom:\s*34px;[\s\S]*grid-template-columns:\s*auto\s+minmax\(0,\s*1fr\);/);
requirePattern('fullscreen player enter exit motion', /\.fullscreen-player\s*\{[\s\S]*opacity:\s*0;[\s\S]*visibility:\s*hidden;[\s\S]*pointer-events:\s*none;[\s\S]*transform:\s*translateY\(42px\)\s*scale\(0\.965\);[\s\S]*transform\s+0\.44s\s+cubic-bezier\(0\.16,\s*1,\s*0\.3,\s*1\),/);
requirePattern('fullscreen player active state', /\.fullscreen-player\.active\s*\{[\s\S]*visibility:\s*visible;[\s\S]*pointer-events:\s*auto;/);
requirePattern('local capsule progress visual', /\.local-player-progress input\s*\{[\s\S]*--progress-value:\s*0%;[\s\S]*height:\s*10px;[\s\S]*border-radius:\s*999px;/);

[
    'Netease Music',
    'Streaming Home',
    '<span>推荐</span>',
    '<span>精选</span>',
    '<span>资料库</span>',
    '<span>播放</span>',
    '<span>下载</span>',
    '<span class="page-kicker">保存</span>',
    '<span>设置</span>',
    '<strong>我的账号</strong>',
    '导入旧 Cookie',
    'Cookie 登录',
    '使用 Cookie 登录',
    '内嵌网页登录',
    '打开网页版二维码',
    '批量保存',
    '保存可用候选',
    '全屏播放',
    '验证保存',
    '账号验收',
    '可从网易云网页请求头复制。',
    '臻音全景声',
    'FLAC 级别，动态和声场更完整。',
    '全景声资源，空间定位更强。',
    '网易云空间音效资源。',
    '暂无可播放音频链接',
    '音质已降级',
    '歌曲已解析，但音质低于请求',
    'MUSIC_U',
    '二级选择菜单',
    'quality-tree',
    'quality-group',
    'quality-submenu',
    'quality-group-head',
    'aria-expanded="false"',
    'quality-chevron',
    '.quality-group.expanded .quality-submenu',
    'quality-current',
    'data-default-summary',
    'data-quality-name',
    '当前：',
    'collection-hero',
    'mode-banner',
    'mode-grid',
    'page-card',
    'page-kicker',
    'iconSvg',
    'const iconMarkup = profile.iconSvg || escapeHtml(profile.icon)',
    '基础音质',
    '高解析 / 母带',
    '空间音频 / 全景声',
].forEach((text) => requireText('Chinese UI copy', text));

[
    '解析会员音质，不隐藏降级原因。',
    'id="hero-song-input"',
    'id="hero-parse-btn"',
    'hero-login-panel',
    'id="hero-account-btn"',
    '打开账号登录',
    'id="album-official-hero"',
    'id="album-hero-card"',
    'id="album-refresh-btn"',
    'function loadOfficialAlbumHero(albumId)',
    "url: '/api/album/official-intro'",
    'loadOfficialAlbumHero();',
    '专辑介绍暂不可用',
    '更新专辑介绍',
].forEach((text) => {
    if (html.includes(text)) {
        fail(`old home hero control should not be present: ${text}`);
    }
});

[
    'quality_downgraded',
    'quality_warning',
    'scan-candidates',
    'ignored_legacy_cookie',
    'import-legacy',
    'X-Download-Local-Path',
    'window.neteaseDesktop.showItemInFolder',
    'recentTrackLimit = 20',
    'window.localStorage.setItem(recentStorageKey',
    'rememberRecentPlay(songData);',
    'navigator.mediaSession.setActionHandler',
    'setTopPlayerState(Boolean(songData.url), false)',
    'function setFullscreenPlaybackProgress(currentTime, duration)',
    'function seekPlayerTo(seconds, options)',
    'function fullscreenProgressTimeFromEvent(event)',
    'function findCenteredLyricIndex()',
    'function scheduleLyricScrollSeek()',
    'function initQualityPanels()',
    'function applyQualityProfilesFromInfo(info)',
    'function renderQrImage(qrImage, qrUrl, qrImageUrl)',
    'function setQrWebLink(qrUrl)',
    'function updateLibraryState()',
    'function getRecentPlays()',
    'function rememberRecentPlay(songData)',
    'function renderRecentPlays()',
    'function appendToPlayQueue(song)',
    'function removeFromPlayQueue(index)',
    'function clearPlayQueue()',
    'function renderQueue()',
    'function queueRow(song, index)',
    'function renderSongComments(data, append)',
    'function loadSongComments(pageNo, append, buttonSelector)',
    'function commentRow(comment, label)',
    'function renderSongWiki(data)',
    'function wikiRow(label, value, detail)',
    'function formatPublishDate(value)',
    'function runBatchDownload(label, ids, quality, buttonSelector, stateSelector)',
    'function collectionSearchRow(item, index, searchType)',
    'function searchTypeLabel(searchType)',
    'function playerIcon(name)',
    'function playQueuedSong(direction, options)',
    'function playTrackCollection(songs, label)',
    'function updateRepeatButton()',
    'function cycleRepeatMode()',
    'function replayCurrentTrack()',
    'function handlePlaybackEnded()',
    "local-player-ended",
    'handlePlaybackEnded();',
    "let repeatMode = 'off'",
    "playQueuedSong(1, { wrap: repeatMode === 'all' })",
    "$('#fullscreen-play-toggle-btn').on('click'",
    "$('#fullscreen-prev-btn').on('click'",
    "$('#fullscreen-next-btn').on('click'",
    "$('#fullscreen-progress').on('pointerdown'",
    "$('#fullscreen-progress').on('keydown'",
    "seekToLyricIndex(index, { skipScroll: true })",
    "event.target.closest('.quality-group-head')",
    "group.classList.toggle('expanded', expanded)",
    "panel.querySelectorAll('.quality-group.expanded').forEach",
    "openHead.setAttribute('aria-expanded', 'false')",
    "activeButton.dataset.qualityName",
    "navigator.mediaSession.setActionHandler('nexttrack'",
    "playTrackCollection(currentSearchTracks, '搜索结果')",
    "playTrackCollection(currentPlaylistTracks, '歌单')",
    "playTrackCollection(currentAlbumTracks, '专辑')",
    "$(document).on('click', '.queue-song'",
    "$(document).on('click', '.queue-add-song'",
    "$(document).on('click', '.queue-remove-song'",
    "$('#queue-clear-btn').on('click'",
    'class="icon-btn queue-add-song"',
    'class="icon-btn queue-remove-song"',
    "addQueue: '<svg",
    "remove: '<svg",
    '.track-row.is-active',
    'function renderSyncedLyrics(lyrics)',
    'function syncLyricHighlight(currentTime)',
    'function sizedCoverUrl(url, size)',
    'function songCoverUrl(songData, size)',
    'songData.pic || songData.picUrl || songData.coverImgUrl || songData.pic_url',
    "sizedCoverUrl(pl.coverImgUrl || '', 240)",
    "songCoverUrl(songData, 160)",
    "songCoverUrl(songData, 768)",
    "sizedCoverUrl(picUrl, 1024)",
    'function bindWindowControlButton(buttonId, actionName, fallback)',
    'window.bindPrimaryWindowControls = function bindPrimaryWindowControls()',
    "bindWindowControlButton('window-minimize-btn', WINDOW_CONTROL_ACTIONS.minimize)",
    "bindWindowControlButton('window-fullscreen-btn', WINDOW_CONTROL_ACTIONS.fullscreen)",
    "bindWindowControlButton('window-close-btn', WINDOW_CONTROL_ACTIONS.close",
    "url: '/api/batch-download'",
    "url: '/api/getcomments'",
    'currentCommentsPage + 1',
    "url: '/api/song/wiki'",
    'qualityProfiles',
    "data: { keyword: keywords, limit: limit, type: searchType }",
    "'.open-artist-search'",
    "$.get('/api/info'",
    "trigger('change')",
    "url: '/ArtistSongs'",
    "热门歌曲",
].forEach((text) => requireText('interaction wiring', text));

[
    '::-webkit-scrollbar',
    '--scrollbar-thumb',
    'scrollbar-width: thin',
    'scrollbar-gutter: stable',
    'album-source-note',
].forEach((text) => requireText('minimal editorial UI system', text));

[
    "previous: '<svg",
    "play: '<svg",
    "pause: '<svg",
    "next: '<svg",
    "${playerIcon('play')}",
    "this.playButton.innerHTML = playerIcon(this.audio.paused ? 'play' : 'pause')",
].forEach((text) => requireText('SVG playback control', text));

forbidPattern('remote script/style resource', /<(script|link)\b[^>]+(?:src|href)=["']https?:\/\//i);
forbidPattern('negative letter spacing', /letter-spacing:\s*-\d/i);
forbidPattern('viewport-scaled font size', /font-size:\s*[^;]*(vw|vh|vmin|vmax)/i);
for (const match of html.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selector = match[1].trim();
    const body = match[2];
    const radius = body.match(/border-radius:\s*(\d+)px/i);
    const radiusValue = radius ? Number(radius[1]) : 0;
    const allowedLargeRadiusSelectors = new Set(['.music-shell', '.my-section', '.settings-menu-card', '.settings-ios-group']);
    if (radius && radiusValue > 11 && radiusValue !== 999 && !allowedLargeRadiusSelectors.has(selector)) {
        fail(`oversized card radius should not be present: ${selector} uses ${radius[1]}px`);
    }
}
forbidPattern('known mojibake snippets', /(缃戞槗|闊宠川|鎵撳紑|涓嬭浇|瑙ｆ瀽|鏈湴|鏈煡|瀹樻柟|澶勭悊|灏侀潰|棰勮|澶у浘|璇锋眰|澶辫触|鈾|鈱|鈻|鈮)/);
forbidPattern('broken HTML placeholder close', /\?\/(?:span|div|option|label|button|strong)>/);
forbidPattern('tool-like product title', /网易云音乐工具箱|Music Toolkit|Netease API/);
forbidPattern('dense hero parser copy', /输入链接，立即解析|解析播放链接、歌词、封面/);
forbidPattern('old idle player copy', /当前未播放|等待选择曲目|还没有歌词。|<h3>歌词<\/h3>|资料库等待更新/);
forbidPattern('removed standalone account page', /id="account-area"/);
forbidPattern('duplicate page ids', /id="album-page-count"[\s\S]*id="album-page-count"|id="settings-area"[\s\S]*id="settings-area"/);
forbidPattern('top playback controls', /id="top-(?:prev|play|next|repeat)-btn"/);
forbidPattern('top status chip', /id="(?:service|runtime)-status"/);
forbidPattern('text playback placeholders', /playButton\.textContent\s*=|playButton\.innerHTML\s*=\s*['"`][^'"`<]*(?:>|&gt;|\|\|)/);

console.log('ui quality checks passed');
