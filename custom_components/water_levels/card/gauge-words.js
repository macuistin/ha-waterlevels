/** The parts of the full gauge that are words: what is so now, and what can be opened. */

import { agoText, numberText, timeText, withUnit } from './data/number-text.js';
import { levelNumbers, otherSensors, sourceOf } from './data/station-details.js';
import { ICONS } from './icons.js';
import { markup } from './markup.js';
import { STAGE_COLOURS } from './scene/stages.js';
import { movement, stageChip, valueText } from './station-words.js';
import { word } from './words.js';

function badge(hass, kind, measurement) {
  if (measurement?.value === undefined) return '';
  return markup`<span class="badge">${ICONS[kind]}${valueText(hass, measurement)}</span>`;
}

function badges(hass, station) {
  const known = [badge(hass, 'temperature', station.temperature), badge(hass, 'flow', station.flow)].filter(Boolean);
  return known.length ? markup`<div class="badges">${known}</div>` : '';
}

function stageWords(hass, station, stage) {
  if (!station.levels.length) return '';
  return stageChip(hass, stage) || markup`<span class="chip plain">${word(hass, 'normal')}</span>`;
}

/** Over the picture: the level now, with how old it is. */
export function wordsNow(hass, station) {
  const { water } = station;
  const age = water.reportedAt && agoText(hass, water.reportedAt);
  const moving = movement(hass, station);
  return markup`<div class="words"><span class="level">${valueText(hass, water)}</span>
      <span class="moment">${moving}${moving && age ? ', ' : ''}${age}</span>
      ${water.stale ? '' : stageWords(hass, station, station.stage)}</div>
    ${badges(hass, station)}`;
}

/** Over the picture during a replay: the level at that time. Nothing in it is of now. */
export function wordsThen(hass, station, { value, stage, time }) {
  return markup`<div class="words"><span class="level">${valueText(hass, { ...station.water, value })}</span>
    <span class="moment">${ICONS.clock}${timeText(hass, time)}</span>${stageWords(hass, station, stage)}</div>`;
}

function fact({ icon, title, detail, entityId }) {
  const words = markup`${icon}<span><b>${title}</b>${detail ? markup`<small>${detail}</small>` : ''}</span>`;
  if (!entityId) return markup`<div class="fact">${words}</div>`;
  return markup`<button class="fact" type="button" data-entity="${entityId}">${words}${ICONS.more}</button>`;
}

function difference(hass, { water }, value) {
  return withUnit(numberText(hass, Math.abs(value), water.decimals), water.unit);
}

/** How far it is to the next level up, or past the highest one reached. */
function nextLevel(hass, station) {
  const flood = station.levels.filter((level) => level.name !== 'low');
  const { value } = station.water;
  const next = flood.findLast((level) => level.value > value);
  const level = next ?? flood[0];
  if (!level) return '';
  const words = { amount: difference(hass, station, level.value - value), level: word(hass, level.name) };
  return fact({
    icon: ICONS.measure,
    title: word(hass, next ? 'below_level' : 'above_level', words),
    detail: word(hass, 'change_level'),
    entityId: level.entityId,
  });
}

function besideTypical(hass, station) {
  const { typical, water } = station;
  if (typical === undefined) return '';
  const apart = Number((water.value - typical).toFixed(water.decimals));
  const [key] = [apart > 0 && 'above_typical', apart < 0 && 'below_typical', 'at_typical'].filter(Boolean);
  return fact({
    icon: ICONS.typical,
    title: word(hass, key, { amount: difference(hass, station, apart) }),
    detail: word(hass, 'typical_is', { amount: valueText(hass, { ...water, value: typical }) }),
  });
}

const SENSOR_ICONS = { temperature: 'temperature', water_temperature: 'temperature', discharge: 'flow' };

/** What there is to know of the river now, and its other sensors. */
export function facts(hass, station) {
  const known = station.water.value !== undefined && !station.water.stale;
  const sensors = otherSensors(hass, station).map(({ entityId, key, name, text }) =>
    fact({ icon: ICONS[SENSOR_ICONS[key] ?? 'measure'], title: entityId === station.flow?.entityId ? valueText(hass, station.flow) : text, detail: name, entityId }),
  );
  return [known && nextLevel(hass, station), known && besideTypical(hass, station), ...sensors].filter(Boolean);
}

/** The levels someone set, each opening the number that holds it. */
export function yourLevels(hass, station) {
  const numbers = station.isLevel ? levelNumbers(hass, station) : [];
  if (!numbers.length) return '';
  return markup`<h3>${word(hass, 'your_levels')}</h3><div class="levels">${numbers.map(
    (number) => markup`<button type="button" data-entity="${number.entityId}">
      <i style="background:${STAGE_COLOURS[number.name].fill}"></i>${word(hass, number.name)} ${valueText(hass, number)}</button>`,
  )}</div>`;
}

/** Whose readings these are, and that nobody official made this. */
export function about(hass, station) {
  const { publisher, page, credit } = sourceOf(hass, station);
  return markup`${publisher ? markup`<p>${word(hass, 'readings_from', { publisher })}</p>` : ''}
    ${credit ? markup`<p>${credit}</p>` : ''}
    <p>${word(hass, 'unofficial')}</p>
    ${page ? markup`<a href="${page}" target="_blank" rel="noreferrer">${word(hass, 'station_page')}</a>` : ''}`;
}
