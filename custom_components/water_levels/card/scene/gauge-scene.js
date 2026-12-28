/** The large picture of the full gauge: the water at one moment, beside a staff with names. */

import { markup } from '../markup.js';
import { HERON_HEIGHT, heron } from './heron.js';
import { landscape, shadeGradient, skyGradient } from './landscape.js';
import { levelScale, spreadOut } from './scale.js';
import { newSceneId } from './scene-id.js';
import { staffBoard } from './staff.js';
import { STAGE_COLOURS } from './stages.js';
import { nameTag, tagWidth } from './tag.js';
import { water, waterBehind, waterGradient } from './water.js';

/** One crest and one trough. The stylesheet moves the water by this much and starts again. */
export const WAVE_LENGTH = 92;
const WAVE_HEIGHT = 5;
const STAFF = { width: 50, margin: 20 };
const TICK_SPACING = 22;
const TAG = { fontSize: 14, gap: 27, reach: 10 };
/** The words stand at the top left. A tag lower than `reach` is under them. */
const WORDS = { margin: 20, gap: 10, reach: 170 };
/** Below this width the words reach as far as the sun and the moon. */
const ROOM_BESIDE_WORDS = 420;
const HERON_SHARE = 0.27;
const SHADE = 0.55;

function wave(width, y) {
  const crests = Array.from({ length: Math.ceil(width / WAVE_LENGTH) + 1 }, () => {
    const half = WAVE_LENGTH / 2;
    return `q${half / 2} ${-WAVE_HEIGHT} ${half} 0t${half} 0`;
  });
  return `M${-WAVE_LENGTH} ${y}${crests.join('')}`;
}

function levelTag(board, level, y, text) {
  const { fill } = STAGE_COLOURS[level.name];
  const end = board.x - TAG.reach;
  const at = board.scale.y(level.value);
  return markup`<path d="M${end} ${y}L${board.x} ${at}h${board.width}" fill="none" stroke="${fill}" stroke-width="4"/>
    ${nameTag({ x: end - tagWidth(text, TAG.fontSize), y, text, name: level.name, fontSize: TAG.fontSize })}`;
}

function tagPlaces(scale, levels, height) {
  const heights = levels.map((level) => scale.y(level.value));
  return spreadOut(heights, TAG.gap, { top: TAG.gap / 2, bottom: height - TAG.gap / 2 });
}

function levelTags(board, levels, { height, nameOf }) {
  const places = tagPlaces(board.scale, levels, height);
  return levels.map((level, i) => levelTag(board, level, places[i], nameOf(level.name)));
}

function standingHeron({ width, height }, { surface, stage, light }) {
  const size = (height * HERON_SHARE) / HERON_HEIGHT;
  if (stage !== 'normal' || surface - height * HERON_SHARE < height * 0.34) return '';
  return heron({ x: width * 0.44, feet: surface + 6, size, opacity: light.stars ? 0.6 : 1 });
}

const staffStart = (width) => width - STAFF.width - STAFF.margin;

function staffScale({ height }, { levels, leastSpan }, values) {
  return levelScale([...values, ...levels.map((level) => level.value)], {
    top: height * 0.14,
    bottom: height,
    least: leastSpan,
  });
}

/** How wide the words over the picture can be, without covering the name of a level. */
export function roomForWords({ size, station, values, nameOf }) {
  const { width, height } = size;
  const { levels } = station;
  if (!station.isLevel) return width - 2 * WORDS.margin;
  const places = tagPlaces(staffScale(size, station, values), levels, height);
  const beside = levels.filter((_, i) => places[i] - TAG.gap / 2 < WORDS.reach);
  const tags = beside.map((level) => TAG.reach + tagWidth(nameOf(level.name), TAG.fontSize));
  return Math.floor(staffStart(width) - Math.max(0, ...tags) - WORDS.gap - WORDS.margin);
}

/**
 * The river standing at `value`. `values` are all the readings of the replay, so that the
 * staff stands still while the water moves.
 */
export function gaugeScene({ size, station, value, stage, values, light, numberText, nameOf }) {
  const { width, height } = size;
  const id = newSceneId();
  const staffX = staffStart(width);
  const { levels } = station;
  const scale = staffScale(size, station, values);
  const board = { x: staffX, width: STAFF.width, scale, levels, numberText };
  const surface = scale.y(value);
  const surfaceAt = (depth) => wave(width, surface + depth * 1.4);
  const outline = `${surfaceAt(0)}V${height}H${-WAVE_LENGTH}Z`;
  return markup`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true">
    <defs>${skyGradient(`${id}-sky`, light.colours)}${waterGradient(`${id}-water`, light.colours)}${shadeGradient(`${id}-shade`, SHADE)}</defs>
    ${landscape(size, light, {
      skyId: `${id}-sky`,
      horizon: height * 0.52,
      disc: width < ROOM_BESIDE_WORDS ? undefined : { x: staffX - width * 0.27, radius: 20 },
    })}
    ${standingHeron(size, { surface, stage, light })}
    <g class="waves">${waterBehind(outline, light.colours)}</g>
    ${station.isLevel ? staffBoard(board, TICK_SPACING) : ''}
    <g class="waves">${water(outline, light.colours, { fillId: `${id}-water`, surfaceAt, depths: [22, 48, 80] })}</g>
    <rect width="${width}" height="${height}" fill="url(#${id}-shade)"/>
    ${levelTags(board, levels, { height, nameOf })}
  </svg>`;
}
