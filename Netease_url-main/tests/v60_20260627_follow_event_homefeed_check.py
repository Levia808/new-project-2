import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


original_account_profile = main.account_profile
original_toplist_detail = main.toplist_detail
original_album_detail = main.album_detail
original_artist_top_songs = main.artist_top_songs
original_toplists = main.enhanced_netease.toplists
original_recommend_resource = main.enhanced_netease.recommend_resource
original_personalized_playlists = main.enhanced_netease.personalized_playlists
original_album_newest = main.enhanced_netease.album_newest
original_user_playlists = main.enhanced_netease.user_playlists
original_artist_sublist = main.enhanced_netease.artist_sublist
original_artist_detail = main.enhanced_netease.artist_detail
original_user_events = main.enhanced_netease.user_events

try:
    main._homefeed_cache.clear()
    main.account_profile = lambda _cookies: {
        'userId': 10001,
        'nickname': 'Account User',
        'vipType': 11,
    }
    main.toplist_detail = lambda _cookies: []
    main.album_detail = lambda _album_id, _cookies: None
    main.artist_top_songs = lambda _artist_id, _cookies: None
    main.enhanced_netease.toplists = lambda _cookies: []
    main.enhanced_netease.recommend_resource = lambda _cookies: []
    main.enhanced_netease.personalized_playlists = lambda _cookies, limit=6: []
    main.enhanced_netease.album_newest = lambda _cookies, limit=6: []
    main.enhanced_netease.user_playlists = lambda _uid, _cookies, limit=5, offset=0: []
    main.enhanced_netease.artist_sublist = lambda _cookies, limit=45: [{
        'id': 401,
        'name': 'Followed Artist',
        'picUrl': 'https://p1.music.126.net/artist.jpg',
        'accountId': 9001,
    }]
    main.enhanced_netease.artist_detail = lambda _artist_id, _cookies: {
        'data': {'artist': {'accountId': 9001}}
    }
    main.enhanced_netease.user_events = lambda _uid, _cookies, limit=4, lasttime=-1: [{
        'id': 7001,
        'eventTime': 1710000000000,
        'json': '{"msg":"真实动态正文：新歌和巡演照片已发布"}',
        'pics': [
            {'originUrl': 'https://p1.music.126.net/event-a.jpg'},
            {'squareUrl': 'https://p1.music.126.net/event-b.jpg'},
        ],
        'type': 35,
    }]

    direct_events = main._build_follow_event_items([{
        'id': '401',
        'title': 'Followed Artist',
        'accountId': '9001',
        'imageUrl': 'https://p1.music.126.net/artist.jpg',
    }], {'MUSIC_U': 'real-account-token', '__csrf': 'csrf-token'}, [])
    if len(direct_events) != 1:
        fail(f'expected direct event normalization to return one event, got {len(direct_events)}')

    artist = main._normalize_artist_home_item({
        'id': 401,
        'name': 'Followed Artist',
        'picUrl': 'https://p1.music.126.net/artist.jpg',
        'accountId': 9001,
    }, 'artist-sublist', 0, 'netease-account-api')
    if artist.get('accountId') != '9001':
        fail('artist accountId was not preserved for user/event lookup')

    event = direct_events[0]
    if not event.get('eventText'):
        fail('follow event text was not normalized')
    if event.get('imageUrls') != ['https://p1.music.126.net/event-a.jpg', 'https://p1.music.126.net/event-b.jpg']:
        fail('follow event images were not normalized')
    if event.get('artistName') != 'Followed Artist':
        fail('follow event artist name was not preserved')
    if event.get('source') != 'enhanced_api:/user/event':
        fail('follow event source was not preserved')

    fallback_posts = main._build_follow_social_posts([{
        'id': '401',
        'title': 'Followed Artist',
        'subtitle': 'Artist profile',
        'imageUrl': 'https://p1.music.126.net/artist.jpg',
    }], {'MUSIC_U': 'real-account-token', '__csrf': 'csrf-token'}, [])
    if not fallback_posts:
        fail('social-style fallback posts were not generated')
    if not fallback_posts[0].get('eventText'):
        fail('social-style fallback post text was not generated')
finally:
    main.account_profile = original_account_profile
    main.toplist_detail = original_toplist_detail
    main.album_detail = original_album_detail
    main.artist_top_songs = original_artist_top_songs
    main.enhanced_netease.toplists = original_toplists
    main.enhanced_netease.recommend_resource = original_recommend_resource
    main.enhanced_netease.personalized_playlists = original_personalized_playlists
    main.enhanced_netease.album_newest = original_album_newest
    main.enhanced_netease.user_playlists = original_user_playlists
    main.enhanced_netease.artist_sublist = original_artist_sublist
    main.enhanced_netease.artist_detail = original_artist_detail
    main.enhanced_netease.user_events = original_user_events
    main._homefeed_cache.clear()

print('follow event homefeed checks passed')
