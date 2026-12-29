/** The picture on a small square: the last day as the water, low enough to leave the words clear. */

import { markup } from '../markup.js';
import { smoothPath } from './curve.js';
import { skyGradient } from './landscape.js';
import { surfacePoints } from './river-scene.js';
import { levelScale } from './scale.js';
import { newSceneId } from './scene-id.js';
import { water, waterGradient } from './water.js';

/** The surface stays in this part of the picture, over the words at the bottom. */
const SURFACE = { highest: 0.52, lowest: 0.74 };

export function smallScene({ size, station, series, light }) {
  const { width, height } = size;
  const id = newSceneId();
  const scale = levelScale(series.map((reading) => reading.value), {
    top: height * SURFACE.highest,
    bottom: height * SURFACE.lowest,
    least: station.leastSpan,
  });
  const points = surfacePoints(series, scale, width);
  const surfaceAt = (depth) => smoothPath(points.map(([x, y]) => [x, y + depth]));
  const outline = `${surfaceAt(0)}V${height}H0Z`;
  return markup`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true">
    <defs>${skyGradient(`${id}-sky`, light.colours)}${waterGradient(`${id}-water`, light.colours)}</defs>
    <rect width="${width}" height="${height * 1.5}" fill="url(#${id}-sky)"/>
    ${water(outline, light.colours, { fillId: `${id}-water`, surfaceAt, depths: [9] })}
    <path d="${outline}" fill="#062b38" opacity=".35"/>
  </svg>`;
}
