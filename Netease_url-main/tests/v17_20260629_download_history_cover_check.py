import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


cover_url = 'http://p1.music.126.net/download-cover.jpg'
history_item = {
    'task_id': 'cover-unit',
    'music_id': '33894312',
    'name': 'Download Cover Song',
    'artist': 'Artist',
    'album': 'Album',
    'status': 'failed',
    'progress': 0,
    'song': {'al': {'picUrl': cover_url}},
}

public = main.api_service._download_history_public(history_item)
expected = 'https://p1.music.126.net/download-cover.jpg'
for key in (
    'cover_url',
    'coverUrl',
    'coverImgUrl',
    'imageUrl',
    'image_url',
    'picUrl',
    'pic_url',
    'albumPic',
    'album_pic',
):
    if public.get(key) != expected:
        fail(f'download history should expose {key} as normalized cover URL')

if public.get('primary_action', {}).get('action') != 'retry':
    fail('download history cover normalization must not break primary action')

direct_item = {
    'task_id': 'cover-direct',
    'music_id': '33894313',
    'status': 'queued',
    'image_url': '//p2.music.126.net/direct-cover.jpg',
}
direct_public = main.api_service._download_history_public(direct_item)
if direct_public.get('cover_url') != 'https://p2.music.126.net/direct-cover.jpg':
    fail('download history should normalize protocol-relative cover URLs')

print('download history cover checks passed')
