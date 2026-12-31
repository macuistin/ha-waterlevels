/** The parts of the full gauge that are words: what is so now, and what can be opened. */

import { agoText, dateText, timeText } from './data/number-text.js';
import { levelNumbers, otherSensors, sourceOf } from './data/station-details.js';
import { ICONS } from './icons.js';
import { markup } from './markup.js';
import { STAGE_COLOURS } from './scene/stages.js';
import { besideTypical, nextLevel } from './station-facts.js';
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

/** Why the graph is empty: the gauge stopped sending, or there is nothing to draw yet. */
export function whyNoHistory(hass, { water, isSilent, quietSince }) {
  if (isSilent) {
    if (!quietSince) return word(hass, 'silent_since_added');
    return word(hass, 'silent_since', { when: dateText(hass, quietSince) });
  }
  if (!water.stale || !water.reportedAt) return word(hass, 'no_history');
  return word(hass, 'silent_since', { when: timeText(hass, water.reportedAt) });
}

/** Over the picture: the level now, with how old it is. */
export function wordsNow(hass, station) {
  const { water } = station;
  const age = water.reportedAt && agoText(hass, water.reportedAt);
  const moving = station.isSilent ? word(hass, 'not_sending') : movement(hass, station);
  const level = station.isSilent ? word(hass, 'no_reading') : valueText(hass, water);
  return markup`<div class="words"><span class="level">${level}</span>
      <span class="moment">${moving}${moving && age ? ', ' : ''}${age}</span>
      ${water.stale ? '' : stageWords(hass, station, station.stage)}</div>
    ${badges(hass, station)}`;
}

/** Over the picture during a replay: the station as it was at `time`. Nothing in it is of now. */
export function wordsThen(hass, station, time) {
  return markup`<div class="words"><span class="level">${valueText(hass, station.water)}</span>
      <span class="moment">${ICONS.clock}${timeText(hass, time)}</span>${stageWords(hass, station, station.stage)}</div>
    ${badges(hass, station)}`;
}

/** One fact, but for its title: a replay changes that alone, so a button in use stays. */
export function factFrame({ icon, detail, entityId }) {
  const words = markup`${icon}<span><b></b>${detail ? markup`<small>${detail}</small>` : ''}</span>`;
  if (!entityId) return markup`<div class="fact">${words}</div>`;
  return markup`<button class="fact" type="button" data-entity="${entityId}">${words}${ICONS.more}</button>`;
}

function nextLevelFact(hass, station) {
  const next = nextLevel(hass, station);
  if (!next) return '';
  const { text, entityId } = next;
  return { icon: ICONS.measure, title: text, detail: word(hass, 'change_level'), entityId };
}

function typicalFact(hass, station) {
  const beside = besideTypical(hass, station);
  if (!beside) return '';
  const typical = valueText(hass, { ...station.water, value: station.typical });
  return { icon: ICONS.typical, title: beside.text, detail: word(hass, 'typical_is', { amount: typical }) };
}

const SENSOR_ICONS = { temperature: 'temperature', water_temperature: 'temperature', discharge: 'flow' };

/** What there is to know of the river, and its other sensors, whose words `textOf` gives. */
export function facts(hass, station, textOf) {
  const known = station.water.value !== undefined && !station.water.stale;
  const sensors = otherSensors(hass, station, textOf).map(({ entityId, key, name, text }) => ({
    icon: ICONS[SENSOR_ICONS[key] ?? 'measure'],
    title: entityId === station.flow?.entityId ? valueText(hass, station.flow) : text,
    detail: name,
    entityId,
  }));
  return [known && nextLevelFact(hass, station), known && typicalFact(hass, station), ...sensors].filter(Boolean);
}

/** Who the warnings are from, with the issuer's own page where it has one. */
function issuerLine(hass, { issuer, page }) {
  if (!issuer) return '';
  const words = word(hass, 'from_issuer', { issuer });
  return page
    ? markup`<a href="${page}" target="_blank" rel="noreferrer">${words}</a>`
    : markup`<small>${words}</small>`;
}

/** One warning. Some issuers write a headline alone, and then there is nothing to open. */
function warningWords(hass, warning) {
  const { headline, place, text, language, translated = [], translated_into: into } = warning;
  const languageOf = (part) => (translated.includes(part) ? into : language);
  const mark = translated.length ? markup`<small>${word(hass, 'translated')}</small>` : '';
  const title = markup`<b lang="${languageOf('headline')}">${headline}</b>${place ? markup`<small lang="${language}">${place}</small>` : ''}${mark}`;
  if (!text) return markup`<p class="headline">${title}</p>`;
  return markup`<details><summary>${title}</summary><p lang="${languageOf('text')}">${text}</p></details>`;
}

/**
 * The official warnings in force, as they were written or translated, or that nobody could tell. Nothing is
 * said where there is none: a quiet river needs no words for it.
 */
export function officialWarnings(hass, { official }) {
  if (!official) return '';
  if (!official.isKnown) {
    return markup`<p class="unchecked">${ICONS.warning}${word(hass, 'warnings_not_checked')}</p>${issuerLine(hass, official)}`;
  }
  if (!official.inForce.length) return '';
  return markup`<h3>${ICONS.warning}${word(hass, 'official_warning')}</h3>${official.inForce.map((warning) => warningWords(hass, warning))}${issuerLine(hass, official)}`;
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
