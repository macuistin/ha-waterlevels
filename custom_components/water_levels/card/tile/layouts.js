/** Which layout a river card has: what fits in the room that the dashboard gives it. */

import { large, tall, wall } from './large.js';
import { picture } from './picture.js';
import { line, mini, square } from './small.js';

/** In pixels. A row of Home Assistant's grid is 56 high, with 8 between two. */
const ONE_ROW_BELOW = 90;
const QUARTER_WIDTH_BELOW = 150;
const HALF_WIDTH_BELOW = 260;
const ROOM_FOR_A_CHART = 360;
const WALL = { width: 560, height: 560 };

function tallLayout({ width, height }) {
  if (width < HALF_WIDTH_BELOW) return tall;
  return width >= WALL.width || height >= WALL.height ? wall : large;
}

/** A layout draws a tile (see `tile.js`), and may `settle` it once its words can be measured. */
export function layoutFor(size) {
  const { width, height } = size;
  if (height < ONE_ROW_BELOW) return width < QUARTER_WIDTH_BELOW ? mini : line;
  if (width < QUARTER_WIDTH_BELOW) return square;
  return height < ROOM_FOR_A_CHART ? picture : tallLayout(size);
}
