/** The last day of a river in the space of a word. */

import { markup } from '../markup.js';
import { smoothPath } from './curve.js';

const WIDTH = 86;
const HEIGHT = 32;
const POINTS = 8;
const LEFT = 2;
const RIGHT = 79;
const TOP = 5;
const BOTTOM = 26;
/** The part of a scene's least span that fills a sparkline: a calm river looks calm. */
const LEAST_SHARE = 0.16;

/** `id` names its gradient, and has to be the only one in the card. */
export function sparkline(series, { id, leastSpan }) {
  const values = series.map((reading) => reading.value);
  const lowest = Math.min(...values);
  const span = Math.max(Math.max(...values) - lowest, leastSpan * LEAST_SHARE);
  const last = series.length - 1;
  const points = Array.from({ length: POINTS }, (_, i) => {
    const part = i / (POINTS - 1);
    const value = values[Math.round(last * part)];
    return [LEFT + (RIGHT - LEFT) * part, BOTTOM - ((value - lowest) / span) * (BOTTOM - TOP)];
  });
  const line = smoothPath(points);
  return markup`<svg class="spark" viewBox="0 0 ${WIDTH} ${HEIGHT}" aria-hidden="true">
    <linearGradient id="${id}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".35"/>
      <stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient>
    <path d="${line}V${HEIGHT}H${LEFT}Z" fill="url(#${id})"/>
    <path d="${line}" fill="none" stroke="currentColor" stroke-width="2"/>
    <circle cx="${RIGHT}" cy="${points.at(-1)[1]}" r="3" fill="currentColor"/>
  </svg>`;
}
