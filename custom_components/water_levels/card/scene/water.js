/** The river's water: its surface, its depth and the lines of light in it. */

import { markup } from '../markup.js';

export function waterGradient(id, colours) {
  return markup`<linearGradient id="${id}" x2="0" y2="1"><stop stop-color="${colours.waterTop}"/>
    <stop offset="1" stop-color="${colours.waterDeep}"/></linearGradient>`;
}

/** Water that nothing shows through, to stand behind the staff gauge. */
export function waterBehind(outline, colours) {
  return markup`<path d="${outline}" fill="${colours.waterDeep}"/>`;
}

/**
 * Water of an `outline`. `surfaceAt(depth)` is the path of the line that far below the
 * surface, and `depths` are those that catch the light.
 */
export function water(outline, colours, { fillId, surfaceAt, depths }) {
  const lines = depths.map(
    (depth, i) => markup`<path d="${surfaceAt(depth)}" fill="none" stroke="${colours.glint}"
      stroke-width="1.200" opacity="${0.28 - i * 0.07}"/>`,
  );
  return markup`<path d="${outline}" fill="url(#${fillId})" opacity=".9"/>
    ${lines}
    <path d="${surfaceAt(0)}" fill="none" stroke="${colours.glint}" stroke-width="2.500"/>`;
}
