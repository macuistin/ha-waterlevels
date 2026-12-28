/** The name of a level on its colour, for the staff gauge and the chart. */

import { markup } from '../markup.js';
import { STAGE_COLOURS } from './stages.js';

/** How wide a letter of Barlow is at size 1, with a little to spare. */
const LETTER_WIDTH = 0.55;

export function tagWidth(text, fontSize) {
  return text.length * fontSize * LETTER_WIDTH + fontSize * 1.2;
}

export function nameTag({ x, y, text, name, fontSize }) {
  const { fill, ink } = STAGE_COLOURS[name];
  const width = tagWidth(text, fontSize);
  const height = fontSize * 1.65;
  return markup`<rect x="${x}" y="${y - height / 2}" width="${width}" height="${height}" rx="5" fill="${fill}"/>
    <text class="tag" x="${x + width / 2}" y="${y + fontSize * 0.35}" text-anchor="middle" font-size="${fontSize}"
      font-weight="600" style="fill:${ink}">${text}</text>`;
}
