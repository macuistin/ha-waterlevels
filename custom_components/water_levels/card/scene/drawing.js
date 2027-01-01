/** A country's drawing, in the light of the moment. */

import { markup } from '../markup.js';

/** The height of picture at which a drawing is shown at its own size. */
const FULL_SIZE_AT = 420;
const SCALE = { smallest: 0.45, largest: 1.1 };

function channels(colour) {
  return [1, 3, 5].map((at) => Number.parseInt(colour.slice(at, at + 2), 16));
}

/** A drawing's colours are those of a sunny day. The light of dusk and night is laid over them. */
export function inLight(colour, { colour: veil, alpha }) {
  const over = channels(veil);
  const mixed = channels(colour).map((value, i) => Math.round(value + (over[i] - value) * alpha));
  return `#${mixed.map((value) => value.toString(16).padStart(2, '0')).join('')}`;
}

function path({ d, fill, stroke, width }, veil) {
  if (fill) return markup`<path d="${d}" fill="${inLight(fill, veil)}"/>`;
  return markup`<path d="${d}" fill="none" stroke="${inLight(stroke, veil)}" stroke-width="${width}"
    stroke-linecap="round" stroke-linejoin="round"/>`;
}

export const paths = (shapes, veil) => shapes.map((shape) => path(shape, veil));

/** What stands on the horizon, with its foot at `feet`. */
export function horizonShapes({ width, height }, { horizon }, { feet, veil }) {
  const scale = Math.min(Math.max(height / FULL_SIZE_AT, SCALE.smallest), SCALE.largest);
  return markup`<g class="horizon" transform="translate(${width * horizon.at} ${feet}) scale(${scale})">
    ${paths(horizon.shapes, veil)}</g>`;
}
