export const squareLoaderLayouts = {
  'square-5': {
    rows: 3,
    cols: 3,
    blocks: [
      { row: 1, col: 2 },
      { row: 2, col: 1 },
      { row: 2, col: 2 },
      { row: 2, col: 3 },
      { row: 3, col: 2 },
    ],
  },
  'square-11': {
    rows: 3,
    cols: 4,
    blocks: [
      { row: 1, col: 1 },
      { row: 1, col: 2 },
      { row: 1, col: 3 },
      { row: 1, col: 4 },
      { row: 2, col: 1 },
      { row: 2, col: 2 },
      { row: 2, col: 3 },
      { row: 2, col: 4 },
      { row: 3, col: 1 },
      { row: 3, col: 2 },
      { row: 3, col: 3 },
    ],
  },
  'square-12': {
    rows: 3,
    cols: 4,
    blocks: [
      { row: 1, col: 1 },
      { row: 1, col: 2 },
      { row: 2, col: 1 },
      { row: 1, col: 3 },
      { row: 2, col: 2 },
      { row: 3, col: 1 },
      { row: 1, col: 4 },
      { row: 2, col: 3 },
      { row: 3, col: 2 },
      { row: 2, col: 4 },
      { row: 3, col: 3 },
      { row: 3, col: 4 },
    ],
  },
};

export function isSquareLoaderVariant(variant) {
  return Object.prototype.hasOwnProperty.call(squareLoaderLayouts, variant);
}

export function getSquareLoaderLayout(variant) {
  return squareLoaderLayouts[variant] || squareLoaderLayouts['square-5'];
}
