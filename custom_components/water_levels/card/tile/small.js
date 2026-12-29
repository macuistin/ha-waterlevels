/** The river card where there is little room: a mini, a line among other cards, a square. */

import { ICONS } from '../icons.js';
import { markup } from '../markup.js';
import { smallScene } from '../scene/small-scene.js';
import { sparkline } from '../scene/sparkline.js';
import { newSceneId } from '../scene/scene-id.js';
import { stageColour } from '../scene/stages.js';
import { movement, readingTime } from '../station-words.js';
import { fitLevel, fitWords, levelText, nameLine } from './tile.js';

/** The stage where there is one, or where the river is going. There is no room for both. */
function shortWords({ hass, station, nameOf }) {
  if (station.water.stale || station.stage === 'normal') return movement(hass, station);
  return markup`${ICONS[station.trend]}${nameOf(station.stage)}`;
}

const colour = ({ station }) => stageColour(station, 'var(--river)');

export const mini = {
  name: 'mini',
  isPlain: true,
  draw: (tile) => markup`<span class="bar" style="background:${colour(tile)}"></span>
    ${nameLine(tile)}<span class="now">${levelText(tile)}${tile.station.water.stale ? ICONS.clock : ICONS[tile.station.trend]}</span>`,
  settle: fitLevel,
};

function lineWords(tile) {
  const { hass, station } = tile;
  if (!station.water.stale) return shortWords(tile);
  return markup`${movement(hass, station)}, ${readingTime(hass, station.water)}`;
}

/** Below this width a line has no room for the last 24 hours. */
const ROOM_FOR_SPARKLINE = 260;

export const line = {
  name: 'line',
  isPlain: true,
  draw(tile) {
    const { series, size, station } = tile;
    const past = sparkline(series, { id: newSceneId(), leastSpan: station.leastSpan });
    return markup`<span class="bar" style="background:${colour(tile)}"></span>
      <span class="who">${nameLine(tile)}<span class="now">${lineWords(tile)}</span></span>
      ${size.width < ROOM_FOR_SPARKLINE ? '' : markup`<span class="past" style="color:${colour(tile)}">${past}</span>`}
      ${levelText(tile)}`;
  },
  settle: fitWords,
};

export const square = {
  name: 'square',
  draw: (tile) => markup`<span class="picture">${smallScene(tile)}</span>
    <span class="edge" style="border-color:${stageColour(tile.station, 'transparent')}"></span>
    <span class="words">${nameLine(tile)}${levelText(tile)}<span class="now">${shortWords(tile)}</span></span>`,
  settle: fitWords,
};
