import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


html = (ROOT / 'templates' / 'index.html').read_text(encoding='utf-8')
if "}).slice(0, 36);" not in html:
    fail('frontend recommend song slice limit was not raised to 36')
if 'grid-template-columns: repeat(3, minmax(0, 1fr));' not in html:
    fail('recommend song cards should use a compact three-column grid')
if "const songItems = items.filter(function(item)" not in html:
    fail('recommend page should derive songs only from the recommend section')
if "renderHomeSection('推荐歌单'" not in html:
    fail('recommend page should keep the recommend playlist section')
if "return item && item.type === 'playlist';" not in html:
    fail('recommend playlist section should render playlists only')
for stale in [
    'fallbackTrackItems',
]:
    if stale in html:
        fail(f'recommend page still contains non-song fallback rendering: {stale}')


original_toplists = main.enhanced_netease.toplists
original_local_toplists = main.toplist_detail
original_recommend_resource = main.enhanced_netease.recommend_resource
original_album_newest = main.enhanced_netease.album_newest
original_artist_sublist = main.enhanced_netease.artist_sublist
original_album_detail = main.album_detail
original_artist_top_songs = main.artist_top_songs
original_account_profile = main.account_profile
original_user_playlists = main.enhanced_netease.user_playlists


def make_toplists():
    toplists = []
    for chart_index in range(10):
        tracks = []
        for track_index in range(4):
            tracks.append({
                'id': chart_index * 100 + track_index + 1,
                'first': f'artist {chart_index}-{track_index}',
                'second': f'song {chart_index}-{track_index}',
                'picUrl': f'https://example.test/song-{chart_index}-{track_index}.jpg',
            })
        toplists.append({
            'id': chart_index + 1,
            'name': f'chart {chart_index + 1}',
            'coverImgUrl': f'https://example.test/chart-{chart_index + 1}.jpg',
            'tracks': tracks,
        })
    return toplists


try:
    main._homefeed_cache.clear()
    main.enhanced_netease.toplists = lambda _cookies: make_toplists()
    main.toplist_detail = lambda _cookies: []
    main.enhanced_netease.recommend_resource = lambda _cookies: [
        {
            'id': 2000 + index,
            'name': f'account playlist {index}',
            'picUrl': f'https://example.test/account-playlist-{index}.jpg',
            'copywriter': 'from account',
        }
        for index in range(12)
    ]
    main.enhanced_netease.album_newest = lambda _cookies, limit=12: []
    main.enhanced_netease.artist_sublist = lambda _cookies, limit=45: []
    main.album_detail = lambda _album_id, _cookies: None
    main.artist_top_songs = lambda _artist_id, _cookies: None
    main.account_profile = lambda _cookies: {
        'userId': 10001,
        'nickname': 'Account User',
        'vipType': 11,
    }
    main.enhanced_netease.user_playlists = lambda _uid, _cookies, limit=12, offset=0: []

    homefeed = main.enrich_streaming_homefeed(main.build_streaming_homefeed(), {'MUSIC_U': 'unit-token'})
    recommend = next((section for section in homefeed.get('sections', []) if section.get('id') == 'recommend'), {})
    song_items = [item for item in recommend.get('items', []) if item.get('type') == 'song']
    non_song_items = [item for item in recommend.get('items', []) if item.get('type') != 'song']
    if main.HOMEFEED_TRACK_LIMIT != 36:
        fail(f'expected HOMEFEED_TRACK_LIMIT=36, got {main.HOMEFEED_TRACK_LIMIT}')
    if len(song_items) != 36:
        fail(f'expected 36 recommended songs, got {len(song_items)}')
    if non_song_items:
        fail(f'recommend page should only contain songs, got {len(non_song_items)} non-song items')
    if song_items[0].get('title') != 'song 0-0':
        fail('first recommended song did not preserve toplist track order')
    if song_items[0].get('imageUrl') != 'https://example.test/song-0-0.jpg':
        fail('recommended song card should use the song cover before the chart cover')
    if song_items[-1].get('title') != 'song 8-3':
        fail('recommended song limit should stop at 36 tracks')
finally:
    main.enhanced_netease.toplists = original_toplists
    main.toplist_detail = original_local_toplists
    main.enhanced_netease.recommend_resource = original_recommend_resource
    main.enhanced_netease.album_newest = original_album_newest
    main.enhanced_netease.artist_sublist = original_artist_sublist
    main.album_detail = original_album_detail
    main.artist_top_songs = original_artist_top_songs
    main.account_profile = original_account_profile
    main.enhanced_netease.user_playlists = original_user_playlists
    main._homefeed_cache.clear()


print('recommend song count checks passed')
