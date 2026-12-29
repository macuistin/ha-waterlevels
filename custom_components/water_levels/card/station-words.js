/** What a card says of a station: its trend, its stage and how fresh its reading is. */

import { numberText, timeText, withUnit } from './data/number-text.js';
import { ICONS } from './icons.js';
import { markup } from './markup.js';
import { STAGE_COLOURS } from './scene/stages.js';
import { word } from './words.js';

/** A measurement with its unit, such as "0.86 m", or a dash where there is none. */
export function valueText(hass, { value, unit, decimals }) {
  return value === undefined ? '–' : withUnit(numberText(hass, value, decimals), unit);
}

/** The label of a stage. A river at its normal level needs none. */
export function stageChip(hass, stage) {
  if (stage === 'normal') return '';
  const { fill, ink } = STAGE_COLOURS[stage];
  return markup`<span class="chip" style="background:${fill};color:${ink}">${word(hass, stage)}</span>`;
}

const TRENDS = new Set(['rising', 'falling', 'steady']);

/** The trend with its arrow, or that the reading is old. */
export function movement(hass, station) {
  if (station.water.stale) return markup`${word(hass, 'old_reading')}`;
  if (!TRENDS.has(station.trend)) return '';
  return markup`${ICONS[station.trend]}${word(hass, station.trend)}`;
}

export const isWarned = (station) => Boolean(station.official?.inForce.length);

/** Before a station's name while an official warning is in force there. The gauge has its words. */
export function warningSign(station) {
  return isWarned(station) ? markup`<span class="warned">${ICONS.warning}</span>` : '';
}

/** When the gauge took its reading. */
export function readingTime(hass, { reportedAt }) {
  return reportedAt ? timeText(hass, reportedAt) : '';
}

/** The whole card in words, for a screen reader. */
export function spokenStation(hass, station) {
  const { water, trend, stage } = station;
  return [
    station.name,
    isWarned(station) && word(hass, 'official_warning'),
    water.value === undefined ? word(hass, 'no_reading') : valueText(hass, water),
    water.stale ? word(hass, 'old_reading') : TRENDS.has(trend) && word(hass, trend),
    station.levels.length > 0 && word(hass, stage),
    readingTime(hass, water),
  ]
    .filter(Boolean)
    .join(', ');
}
