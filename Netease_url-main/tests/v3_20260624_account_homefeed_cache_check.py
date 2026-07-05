import os
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


original_base_url = main.enhanced_netease.base_url
original_toplists = main.enhanced_netease.toplists
original_recommend_resource = main.enhanced_netease.recommend_resource
original_album_newest = main.enhanced_netease.album_newest
original_artist_sublist = main.enhanced_netease.artist_sublist
original_account_profile = main.account_profile
original_user_playlists = main.enhanced_netease.user_playlists
original_cookie_env = os.environ.get('COOKIE_FILE')
tmpdir = tempfile.TemporaryDirectory()
cookie_path = Path(tmpdir.name) / 'runtime' / 'config' / 'cookie.txt'
cookie_path.parent.mkdir(parents=True, exist_ok=True)
cookie_path.write_text('MUSIC_U=real-account-token; __csrf=csrf-token', encoding='utf-8')
os.environ['COOKIE_FILE'] = str(cookie_path)

calls = {'recommend': 0}

try:
    main._homefeed_cache.clear()
    main.enhanced_netease.base_url = 'http://enhanced.local:3000'
    main.enhanced_netease.toplists = lambda _cookies: [{
        'id': 101,
        'name': 'Official Chart',
        'coverImgUrl': 'https://p1.music.126.net/chart.jpg',
        'updateFrequency': 'daily',
    }]

    def fake_recommend(_cookies):
        calls['recommend'] += 1
        return [{
            'id': 201,
            'name': 'Account Daily Mix',
            'picUrl': 'https://p1.music.126.net/recommend.jpg',
            'copywriter': 'from account cookie',
        }]

    main.enhanced_netease.recommend_resource = fake_recommend
    main.enhanced_netease.album_newest = lambda _cookies, limit=6: [{
        'id': 301,
        'name': 'Newest Album',
        'picUrl': 'https://p1.music.126.net/album.jpg',
        'artists': [{'name': 'Artist A'}],
    }]
    main.enhanced_netease.artist_sublist = lambda _cookies, limit=6: [{
        'id': 401,
        'name': 'Followed Artist',
        'picUrl': 'https://p1.music.126.net/artist.jpg',
        'alias': ['followed'],
    }]
    main.enhanced_netease.user_playlists = lambda _uid, _cookies, limit=5, offset=0: [{
        'id': 501,
        'name': 'My Playlist',
        'coverImgUrl': 'https://p1.music.126.net/playlist.jpg',
        'creator': {'nickname': 'Me'},
    }]
    main.account_profile = lambda _cookies: {
        'userId': 10001,
        'nickname': 'Account User',
        'vipType': 11,
        'avatarUrl': 'https://p1.music.126.net/avatar.jpg',
    }

    client = main.app.test_client()
    first = client.get('/api/homefeed')
    second = client.get('/api/homefeed')
    if first.status_code != 200 or second.status_code != 200:
        fail('homefeed did not return 200 for cached account payload')

    first_data = first.get_json()['data']
    second_data = second.get_json()['data']
    hydration = first_data.get('officialHydration') or {}
    if hydration.get('loggedIn') is not True:
        fail('logged-in homefeed did not report loggedIn=true')
    if (hydration.get('profile') or {}).get('nickname') != 'Account User':
        fail('account profile summary was not propagated')
    if calls['recommend'] != 1:
        fail(f'cache did not constrain repeat account API calls: {calls["recommend"]}')
    if not (second_data.get('officialHydration') or {}).get('cache', {}).get('hit'):
        fail('second homefeed response did not report cache hit')

    sections = first_data.get('sections') or []
    recommend = next((section for section in sections if section.get('id') == 'recommend'), {})
    featured = next((section for section in sections if section.get('id') == 'featured'), {})
    follow = next((section for section in sections if section.get('id') == 'follow'), {})
    if (recommend.get('items') or [{}])[0].get('title') != 'Account Daily Mix':
        fail('account recommend resource was not used on recommend page')
    if (featured.get('items') or [{}])[0].get('title') != 'Newest Album':
        fail('new album resource was not prepended to featured page')
    if (follow.get('items') or [{}])[0].get('title') != 'Followed Artist':
        fail('followed artist resource was not prepended to follow page')
finally:
    main.enhanced_netease.base_url = original_base_url
    main.enhanced_netease.toplists = original_toplists
    main.enhanced_netease.recommend_resource = original_recommend_resource
    main.enhanced_netease.album_newest = original_album_newest
    main.enhanced_netease.artist_sublist = original_artist_sublist
    main.enhanced_netease.user_playlists = original_user_playlists
    main.account_profile = original_account_profile
    main._homefeed_cache.clear()
    if original_cookie_env is None:
        os.environ.pop('COOKIE_FILE', None)
    else:
        os.environ['COOKIE_FILE'] = original_cookie_env
    tmpdir.cleanup()

print('account homefeed cache checks passed')
