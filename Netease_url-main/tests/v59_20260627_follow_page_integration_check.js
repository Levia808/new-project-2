const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');
const mainPy = fs.readFileSync(path.join(root, 'main.py'), 'utf8');

function requireText(source, text, message) {
  if (!source.includes(text)) {
    throw new Error(message || `Missing text: ${text}`);
  }
}

function requirePattern(source, pattern, message) {
  if (!pattern.test(source)) {
    throw new Error(message || `Missing pattern: ${pattern}`);
  }
}

requireText(mainPy, 'HOMEFEED_FOLLOW_LIMIT = 45', 'Follow backend should hydrate enough artists for wall and pagination');
requireText(mainPy, 'HOMEFEED_FOLLOW_EVENT_ARTIST_LIMIT = 12', 'Follow event scraping should keep a bounded artist request budget');
requireText(mainPy, 'HOMEFEED_FOLLOW_EVENT_LIMIT = 8', 'Follow event scraping should keep a bounded per-artist event request budget');
requireText(mainPy, 'def user_events(', 'Enhanced API client should expose /user/event');
requireText(mainPy, "self.get('/user/event'", 'Enhanced API client should request /user/event');
requireText(mainPy, 'def _event_user_avatar_url', 'Follow event cards should prefer NetEase user avatar fields');
requireText(mainPy, 'def _normalize_follow_event_home_item', 'Follow events should be normalized before reaching the UI');
requireText(mainPy, 'def _build_follow_social_posts', 'Social-style fallback posts should be generated from artist content');
requireText(mainPy, "follow['events'] = event_cards", 'Follow events should be attached to the follow section');
requireText(mainPy, "follow['socialPosts'] = social_posts", 'Social-style fallback posts should be attached to the follow section');

requireText(html, 'let followCurrentPage = 0;', 'Follow page should keep client pagination state');
requireText(html, 'let followArtistsExpanded = false;', 'Follow artist wall should support expand/collapse state');
requireText(html, 'let followStreamState = null;', 'Follow page should keep appendable stream state');
requireText(html, 'let followStreamRequest = null;', 'Follow page should track the active append request');
requireText(html, 'function renderFollowPage(payload)', 'Follow page render function is missing');
requireText(html, 'function loadFollowStreamMore', 'Follow page should load more real artist events when local pages are exhausted');
requireText(html, 'function renderFollowAvatar', 'Follow event avatar rendering should be explicit');
requireText(html, 'function setFollowStreamLoadingUI', 'Follow loading state should update controls without repainting the card list');
requireText(html, 'function homeSectionEvents(payload, id)', 'Follow page should read event data separately from artist wall items');
requireText(html, 'const followSocialPosts = (homeSection(payload, \'follow\').socialPosts || []).filter(Boolean);', 'Follow page should expose social-style fallback posts');
requireText(html, 'const followFeedItems = followEvents.length ? followEvents : followSocialPosts;', 'Follow page should prefer real events and fall back to social-style posts');
requireText(html, 'const visibleArtistItems = followArtistsExpanded ? followBaseItems : followBaseItems.slice(0, 4);', 'Artist wall should show four artists before expansion');
requireText(html, 'data-follow-action="all-artists"', 'View-all artist action is missing');
requireText(html, 'toast(followArtistsExpanded ?', 'Artist wall expand/collapse feedback is missing');
requireText(html, 'home-follow-event-text', 'Follow page should render concrete event text');
requireText(html, 'home-follow-event-images', 'Follow page should render concrete event images');
requireText(html, 'home-follow-event-meta', 'Follow page should expose a social-style metadata row');
requireText(html, 'home-follow-event-badge', 'Follow page should label event source/fallback state');
requireText(html, 'home-follow-feed full', 'Follow updates should occupy the full content column');
requireText(html, 'loadFollowStreamMore();', 'Next page should request more artist events instead of staying disabled');
requireText(html, 'url: force ? `/api/homefeed?refresh=1&_=${Date.now()}` : \'/api/homefeed\'', 'Force refresh should bypass stale homefeed cache');
requireText(mainPy, 'def _homefeed_cache_clear', 'Homefeed cache should support explicit refresh');
requireText(mainPy, "request.args.get('refresh')", 'Homefeed endpoint should accept a refresh query parameter');
requireText(html, '暂无可用艺人动态', 'Follow page should explain missing real event data');
requireText(html, '优先读取关注艺人账号动态的正文与图片', 'Follow page should state the real event data source explicitly');

requirePattern(html, /\.home-follow-wall-main\s*\{[\s\S]*grid-template-columns:\s*repeat\(4,\s*minmax\(0,\s*1fr\)\)/, 'Artist wall should render as a single row of four cards on desktop');
requirePattern(html, /\.home-follow-artist-card:hover\s*\{[\s\S]*transform:\s*translateY\(-5px\)/, 'Artist cards should keep hover lift motion');
requirePattern(html, /\.follow-page-next:hover \.follow-page-button-box,[\s\S]*?transform:\s*translateX\(56px\)/, 'Next page arrow animation should move right');
requirePattern(html, /\.follow-page-button:focus,[\s\S]*?box-shadow:\s*none/, 'Pagination buttons should not keep the blue focus ring');
requirePattern(html, /\.home-follow-event-images\s*\{[\s\S]*grid-template-columns:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\)/, 'Follow event image grid should stay aligned');
requirePattern(html, /\.home-follow-feed\.full \.home-follow-post\s*\{[\s\S]*grid-template-columns:\s*52px minmax\(0,\s*1fr\)/, 'Full-width follow feed cards should use a readable single-column timeline layout');
requirePattern(html, /function renderFollowAvatar\(item\) \{[\s\S]*const avatarUrl = item\.avatarUrl \|\| item\.picUrl \|\| item\.img1v1Url \|\| item\.accountAvatarUrl \|\| '';/, 'Follow avatars should not fall back to event imageUrl');
requirePattern(html, /stream\.loading = true;[\s\S]*setFollowStreamLoadingUI\(true, stream\.status\);[\s\S]*followStreamRequest = \$\.ajax/, 'Follow loading should update only status/button before request');
if (html.includes('home-follow-layout">${infoCard}')) {
  throw new Error('Follow overview should not render the old left-side info/gallery block');
}
if (html.includes('stream.loading = true;\n                stream.status = `正在加载 ${artist.title || \'关注艺人\'} 的更多动态...`;\n                renderFollowPage(homeFeedPayload || {});')) {
  throw new Error('Follow load-more should not repaint the full page while entering loading state');
}

console.log('follow page integration ok');
