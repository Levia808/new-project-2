const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const file = path.join(root, 'src', 'views', 'downloads.vue');
const source = fs.readFileSync(file, 'utf8');

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(
  source.includes("import { resizeImageUrl } from '@/utils/image'"),
  'downloads view must reuse shared image URL normalization'
);
assert(
  source.includes('v-if="coverUrl(task)"') &&
    source.includes(':src="coverUrl(task)"') &&
    source.includes('v-else class="cover-fallback"'),
  'download history rows must render an image before falling back to the placeholder'
);

[
  'task.cover_url',
  'task.coverUrl',
  'task.coverImgUrl',
  'task.imageUrl',
  'task.image_url',
  'task.pic_url',
  'task.picUrl',
  'task.album_pic',
  'task.albumPic',
  'album.picUrl',
  'album.coverImgUrl',
  'song.picUrl',
  'song.coverImgUrl',
  'songAlbum.picUrl',
  'songAlbum.coverImgUrl',
  'metadata.picUrl',
  'metadata.coverImgUrl',
  'metadata.cover_url',
].forEach(field => {
  assert(source.includes(field), `downloads cover resolver missing ${field}`);
});

assert(
  source.includes('return resizeImageUrl(url, 96);'),
  'download history cover should request compact artwork instead of full-size images'
);

console.log('Download history cover check passed.');
