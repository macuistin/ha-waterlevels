/** The picture on a river card: the last day as the river's surface, up to its staff gauge. */

import { markup } from '../markup.js';
import { smoothPath } from './curve.js';
import { HERON_HEIGHT, heron } from './heron.js';
import { landscape, skyGradient } from './landscape.js';
import { levelScale } from './scale.js';
import { levelBand, staffBoard } from './staff.js';
import { water, waterBehind, waterGradient } from './water.js';

/** The last day is drawn through this many points: more shows ripples, not the river. */
const SURFACE_POINTS = 9;
const STAFF_MARGIN = 16;
const TICK_SPACING = 15;
/** Below this width the words reach as far as the heron and the sun. */
const ROOM_BESIDE_WORDS = 330;
const HERON_SHARE = 0.35;
const TOP_MARGIN = 14;

let scenes = 0;

function surfacePoints(series, scale, end) {
  const last = series.length - 1;
  return Array.from({ length: SURFACE_POINTS }, (_, i) => {
    const part = i / (SURFACE_POINTS - 1);
    return [end * part, scale.y(series[Math.round(last * part)].value)];
  });
}

/** The heron stands in calm water only, and only where it covers nothing. */
function standingHeron({ size, station, points, light }) {
  if (size.width < ROOM_BESIDE_WORDS || station.stage !== 'normal') return '';
  const [x, feet] = points[Math.round((SURFACE_POINTS - 1) * 0.8)];
  const height = size.height * HERON_SHARE;
  if (feet - height < TOP_MARGIN) return '';
  return heron({ x, feet: feet + 6, size: height / HERON_HEIGHT, opacity: light.stars ? 0.6 : 1 });
}

function shade(id) {
  return markup`<linearGradient id="${id}"><stop stop-color="#062b38" stop-opacity=".72"/>
    <stop offset=".62" stop-color="#062b38" stop-opacity="0"/></linearGradient>`;
}

/**
 * `size` is in pixels, `series` the last day's evenly spaced readings and `light` from
 * `lightAt`. A station that has only its flow gets no staff: a staff gauge reads levels.
 */
export function riverScene({ size, station, series, light, numberText }) {
  const { width, height } = size;
  const small = width < 260;
  const id = `river-${(scenes += 1)}`;
  const boardWidth = small ? 30 : 46;
  const staffX = width - boardWidth - STAFF_MARGIN;
  const values = [...series.map((reading) => reading.value), ...station.levels.map((l) => l.value)];
  const scale = levelScale(values, { top: height * 0.1, bottom: height, least: station.leastSpan });
  const board = { x: staffX, width: boardWidth, scale, levels: station.levels, numberText };
  const points = surfacePoints(series, scale, staffX);
  const now = points.at(-1)[1];
  const band = (submerged) =>
    station.levels
      .filter((level) => scale.y(level.value) > now === submerged)
      .map((level) => levelBand(board, level, { submerged }));
  const surfaceAt = (depth) =>
    `${smoothPath(points.map(([x, y]) => [x, y + depth]))}L${width} ${now + depth}`;
  return markup`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true">
    <defs>${skyGradient(`${id}-sky`, light.colours)}${waterGradient(`${id}-water`, light.colours)}${shade(`${id}-shade`)}</defs>
    ${landscape(size, light, {
      skyId: `${id}-sky`,
      horizon: height * 0.55,
      disc: size.width < ROOM_BESIDE_WORDS ? undefined : { x: staffX - 34, radius: 14 },
    })}
    ${standingHeron({ size, station, points, light })}
    ${waterBehind(size, light.colours, surfaceAt(0))}
    ${station.isLevel ? markup`${staffBoard(board, TICK_SPACING)}${band(false)}` : ''}
    ${water(size, light.colours, { fillId: `${id}-water`, surfaceAt, depths: [11, 24, 40] })}
    ${band(true)}
    <rect width="${width}" height="${height}" fill="url(#${id}-shade)"/>
  </svg>`;
}
