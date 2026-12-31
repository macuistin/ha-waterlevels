/** The markup of the add screen. */

import { convertLength } from '../data/length.js';
import { numberText, withUnit } from '../data/number-text.js';
import { ICONS } from '../icons.js';
import { markup, trusted } from '../markup.js';
import { word } from '../words.js';

const NEAR = 10;

/** "1.2 km", or in miles where Home Assistant measures in them. */
export function distanceText(hass, metres) {
  const unit = hass.config?.unit_system?.length === 'mi' ? 'mi' : 'km';
  const value = convertLength(metres, 'm', unit);
  return withUnit(numberText(hass, value, value < NEAR ? 1 : 0), unit);
}

function whereText(hass, station) {
  const distance = word(hass, 'from_home', { distance: distanceText(hass, station.distance) });
  return [station.river, distance].filter(Boolean).join(' · ');
}

const aboutText = (hass, station) => (station.added ? word(hass, 'added') : station.measures.join(', '));

/** Whether there is no room for another of this station's kind. */
export const isRefused = (station, { count, most }) => station.counts && most !== null && count >= most;

function addButton(hass, station, room, isAdding) {
  if (station.added) return markup`<span class="mark added" aria-hidden="true">✓</span>`;
  const label = `${word(hass, isAdding ? 'adding' : 'add')} ${station.name}`;
  const isOff = isAdding || isRefused(station, room);
  return markup`<button class="mark add${isAdding && trusted(' busy')}" type="button" data-add="${station.unique_id}"
    aria-label="${label}"${isOff && trusted(' disabled')}>${isAdding ? '' : '+'}</button>`;
}

export function stationRow(hass, station, room, isAdding) {
  return markup`<div class="found"><button class="who" type="button" data-pick="${station.unique_id}">
    <b>${station.name}</b><small>${whereText(hass, station)}</small>
    <small>${isAdding ? word(hass, 'adding') : aboutText(hass, station)}</small></button>
    ${addButton(hass, station, room, isAdding)}</div>`;
}

/** The chosen station, under the map. */
export function chosenStation(hass, station, room, { isAdding, isBeingRead }) {
  const action = station.added
    ? markup`<button class="main" type="button" data-open="${station.unique_id}"${isBeingRead && trusted(' disabled')}>${word(hass, isBeingRead ? 'getting_readings' : 'open_station')}</button>`
    : markup`<button class="main" type="button" data-add="${station.unique_id}"${(isAdding || isRefused(station, room)) && trusted(' disabled')}>${word(hass, isAdding ? 'adding' : 'add_this')}</button>`;
  const about = isBeingRead ? word(hass, 'first_readings') : aboutText(hass, station);
  return markup`<div class="top"><b>${station.name}</b>
      <button class="round unpick" type="button" aria-label="${word(hass, 'close')}">${ICONS.close}</button></div>
    <small>${whereText(hass, station)}</small><small>${about}</small>${action}`;
}

export function countriesButton(hass, countries) {
  const chosen = countries.filter((country) => country.chosen);
  const text = chosen.length && chosen.length < 3
    ? chosen.map((country) => country.name).join(', ')
    : word(hass, 'countries_chosen', { count: chosen.length });
  return markup`${text} ▾`;
}

export function countryList(hass, countries) {
  const boxes = countries.map(
    (country) => markup`<label><input type="checkbox" value="${country.value}"${country.chosen && trusted(' checked')}><span>${country.name}</span></label>`,
  );
  return markup`<input type="search" class="filter" placeholder="${word(hass, 'filter_countries')}" aria-label="${word(hass, 'filter_countries')}">
    <div class="boxes">${boxes}</div>`;
}

export function fullNote(hass, { count, most }) {
  if (most === null || count < most) return '';
  return markup`<b>${word(hass, 'full_title', { count })}</b><p>${word(hass, 'full_text')}</p>
    <button class="manage" type="button">${word(hass, 'manage_stations')}</button>`;
}
