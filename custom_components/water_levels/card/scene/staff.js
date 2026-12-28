/** The staff gauge: a board with a scale, and the station's levels marked on it. */

import { markup } from '../markup.js';
import { STAGE_COLOURS } from './stages.js';

const INK = '#1b2a30';
const STEPS = [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500];
/** A board narrower than this has no room for numbers. */
const ROOM_FOR_NUMBERS = 40;
const NUMBER_CLEARANCE = 9;
const WHOLE_NUMBERS_FROM = 5;

function stepFor(scale, spacing) {
  return STEPS.find((step) => scale.pixelsPer(step) >= spacing) ?? STEPS.at(-1);
}

function isClear(scale, levels, y) {
  return levels.every((level) => Math.abs(scale.y(level.value) - y) >= NUMBER_CLEARANCE);
}

function tick({ x, width, scale, levels, numberText }, value, hasNumber, step) {
  const y = scale.y(value);
  const line = markup`<path d="M${x} ${y}h${hasNumber ? 12 : 7}" stroke="${INK}" stroke-width="2"/>`;
  const inside = y > scale.top + NUMBER_CLEARANCE && y < scale.bottom - NUMBER_CLEARANCE;
  if (!hasNumber || width < ROOM_FOR_NUMBERS || !inside || !isClear(scale, levels, y)) return line;
  const text = numberText(value, step < WHOLE_NUMBERS_FROM ? 1 : 0);
  return markup`${line}<text x="${x + width - 5}" y="${y + 4.5}" text-anchor="end" font-size="13"
    font-weight="600" fill="${INK}">${text}</text>`;
}

function ticks(board, spacing) {
  const { scale } = board;
  const step = stepFor(scale, spacing);
  const first = Math.ceil(scale.low / step);
  const count = Math.max(Math.floor(scale.high / step) - first + 1, 0);
  return Array.from({ length: count }, (_, i) => first + i).map((n) =>
    tick(board, n * step, n % 2 === 0, step),
  );
}

/** The board itself. The water is drawn over it, so what is under water looks it. */
export function staffBoard(board, spacing) {
  const { x, width, scale } = board;
  return markup`<rect x="${x}" y="${scale.top - 6}" width="${width}" height="${scale.bottom}"
    rx="3" fill="#f7fafa"/>${ticks(board, spacing)}`;
}

/** A level as a band across the board, with a tail that fades out over the river. */
export function levelBand({ x, width, scale }, { name, value }, { submerged }) {
  const y = scale.y(value);
  const { fill } = STAGE_COLOURS[name];
  const tail = [18, 12, 6].map(
    (length, i) => markup`<path d="M${x - length} ${y}h6" stroke="${fill}" stroke-width="4"
      opacity="${0.25 + i * 0.25}"/>`,
  );
  return markup`${submerged ? '' : tail}<path d="M${x} ${y}h${width}" stroke="${fill}"
    stroke-width="5" opacity="${submerged ? 0.8 : 1}"/>`;
}
