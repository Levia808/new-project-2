const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const coverRow = read('src/components/CoverRow.vue');
const cover = read('src/components/Cover.vue');
const progressiveImage = read('src/components/ProgressiveImage.vue');

assert(
  coverRow.includes("'playlist-card': type === 'playlist'"),
  'playlist flip card class must only be applied to playlist rows'
);

assert(
  coverRow.includes("'playlist-card__content': type === 'playlist'"),
  'playlist flip card content layer must only be applied to playlist rows'
);

assert(
  coverRow.includes(':style="getItemStyles(item)"') &&
    coverRow.includes('--playlist-card-cover') &&
    coverRow.includes('background-image: var(--playlist-card-cover);') &&
    coverRow.includes('filter: blur(22px)'),
  'playlist card content must use the cover image as a blurred hover background'
);

assert(
  coverRow.includes(':disable-navigation="type === \'playlist\'"') &&
    coverRow.includes("@click=\"handleItemClick(item)\"") &&
    coverRow.includes("this.$router.push({ name: this.type, params: { id: item.id } });"),
  'playlist card click handling must route the whole card to the playlist page'
);

assert(
  coverRow.includes('imageSize: { type: Number, default: 512 }') &&
    coverRow.includes("this.type === 'playlist'") &&
    coverRow.includes('Math.max(this.imageSize, 1024)') &&
    coverRow.includes('aspect-ratio: 1 / 1;'),
  'playlist cards must use square layout and request high-resolution playlist covers'
);

assert(
  coverRow.includes('perspective: 1000px;') &&
    coverRow.includes('transform: rotateX(-90deg);') &&
    coverRow.includes('transform-origin: bottom;') &&
    coverRow.includes('cubic-bezier(0.175, 0.885, 0.32, 1.275)'),
  'playlist cards must keep the requested hover flip motion'
);

assert(
  coverRow.includes('::v-deep .progressive-image') &&
    cover.includes('<ProgressiveImage') &&
    progressiveImage.includes('progressive-image__mosaic') &&
    progressiveImage.includes('handleLoad(event)'),
  'playlist card styling must preserve the existing progressive image loading component'
);

console.log('Playlist card style contract check passed.');
