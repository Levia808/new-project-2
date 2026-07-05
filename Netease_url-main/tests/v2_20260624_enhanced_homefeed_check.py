import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main


def fail(message):
    raise SystemExit(message)


original_toplists = main.enhanced_netease.toplists
original_base_url = main.enhanced_netease.base_url

try:
    main.enhanced_netease.base_url = 'http://enhanced.local:3000'

    def fake_toplists(_cookies):
        return [
            {
                'id': 19723756,
                'name': 'Enhanced Rising Chart',
                'coverImgUrl': 'https://p1.music.126.net/test-cover.jpg',
                'updateFrequency': 'Updated now',
            }
        ]

    main.enhanced_netease.toplists = fake_toplists
    client = main.app.test_client()
    response = client.get('/api/homefeed')
    if response.status_code != 200:
        fail(f'/api/homefeed returned {response.status_code}')

    data = response.json.get('data') or {}
    hydration = data.get('officialHydration') or {}
    if hydration.get('sources_used') != ['enhanced_api:/toplist/detail']:
        fail(f"enhanced source was not used: {hydration.get('sources_used')}")

    sections = data.get('sections') or []
    featured = next((section for section in sections if section.get('id') == 'featured'), None)
    if not featured or not featured.get('items'):
        fail('featured section is missing enhanced items')

    item = featured['items'][0]
    if item.get('title') != 'Enhanced Rising Chart':
        fail(f"unexpected enhanced item title: {item.get('title')}")
    if item.get('imageUrl') != 'https://p1.music.126.net/test-cover.jpg':
        fail(f"enhanced cover was not propagated: {item.get('imageUrl')}")
    if item.get('imageSource') != 'netease-official-api':
        fail(f"unexpected imageSource: {item.get('imageSource')}")
finally:
    main.enhanced_netease.toplists = original_toplists
    main.enhanced_netease.base_url = original_base_url

print('enhanced homefeed checks passed')
