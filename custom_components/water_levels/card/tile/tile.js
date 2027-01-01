/** What every layout of the river card is drawn from. */

import { drawingOf } from '../data/drawings.js';
import { recentSeries } from '../data/history.js';
import { numberText } from '../data/number-text.js';
import { lightAt } from '../scene/daylight.js';
import { valueText, warningSign } from '../station-words.js';
import { markup } from '../markup.js';
import { word } from '../words.js';

export const HOURS = 24;
const READINGS = 49;

/** `points` are the recorded readings of the last day, or undefined until they are known. */
export function newTile({ hass, station, points, size, whenRead }) {
  const { value = 0, stale } = station.water;
  return {
    hass,
    station,
    size,
    drawing: drawingOf(station, whenRead),
    hasHistory: Boolean(points?.length),
    series: recentSeries(points, value, { hours: HOURS, count: READINGS }),
    light: lightAt(station, Date.now(), { faded: stale || station.water.value === undefined }),
    numberText: (number, decimals) => numberText(hass, number, decimals),
    nameOf: (name) => word(hass, name),
  };
}

export const nameLine = ({ station }) => markup`<span class="name">${warningSign(station)}${station.name}</span>`;
export const levelText = ({ hass, station }) =>
  markup`<span class="level">${valueText(hass, station.water)}</span>`;

/** How much smaller a text has to be for the place it has. A phone can enlarge all text. */
export function fitting({ scrollWidth: needed, clientWidth: room }) {
  return needed > room ? (room / needed).toFixed(3) : '1';
}

export function fitLevel(button) {
  button.style.setProperty('--level-scale', fitting(button.querySelector('.level')));
}

/** The short words give up their arrow first, as a word cut off says less than none. */
export function fitWords(button) {
  fitLevel(button);
  const words = button.querySelector('.now');
  if (words.scrollWidth <= words.clientWidth) return;
  button.classList.add('tight');
  button.style.setProperty('--now-scale', fitting(words));
}
