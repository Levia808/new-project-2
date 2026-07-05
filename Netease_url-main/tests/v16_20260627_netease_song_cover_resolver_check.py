import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


song_with_album_url = {
    'id': 33894312,
    'name': 'cover url song',
    'al': {
        'name': 'album',
        'picUrl': 'https://p1.music.126.net/real-cover.jpg',
    },
}
if main._song_cover_url(song_with_album_url) != 'https://p1.music.126.net/real-cover.jpg':
    fail('song cover resolver should read NetEase al.picUrl')


song_with_numeric_pic = {
    'id': 33894312,
    'name': 'numeric cover song',
    'al': {
        'name': 'album',
        'pic': 109951166361218466,
    },
}
numeric_cover = main._song_cover_url(song_with_numeric_pic)
if not numeric_cover.startswith('https://p3.music.126.net/') or '109951166361218466.jpg?param=600y600' not in numeric_cover:
    fail(f'song cover resolver should convert NetEase numeric pic id, got {numeric_cover}')


song_item = main._normalize_song_home_item(song_with_album_url, 'unit', 0, 'unit-test')
if song_item.get('imageUrl') != 'https://p1.music.126.net/real-cover.jpg':
    fail('recommended song home item should expose imageUrl from al.picUrl')


toplist_item = main._normalize_toplist_song_home_item(
    {'id': 1, 'name': 'chart', 'coverImgUrl': 'https://example.test/chart.jpg'},
    {'id': 2, 'second': 'song', 'first': 'artist', 'al': {'picUrl': 'https://example.test/song.jpg'}},
    'chart-song',
    0,
)
if toplist_item.get('imageUrl') != 'https://example.test/song.jpg':
    fail('toplist song should prefer song album cover before chart cover')


print('netease song cover resolver checks passed')
