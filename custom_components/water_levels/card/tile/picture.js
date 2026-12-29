/** The river card as a picture: the river up to its staff gauge, in three widths and heights. */

import { ICONS } from '../icons.js';
import { markup } from '../markup.js';
import { riverScene } from '../scene/river-scene.js';
import { movement, readingTime, stageChip, valueText } from '../station-words.js';
import { fitLevel, fitting, levelText, nameLine } from './tile.js';

/** In pixels. */
const SMALL_WIDTH = 260;
const STRIP_HEIGHT = 130;

const isSmall = ({ size }) => size.width < SMALL_WIDTH;
const isStrip = ({ size }) => size.height < STRIP_HEIGHT;

function extra({ hass }, kind, measurement) {
  if (measurement?.value === undefined) return '';
  return markup`<span class="extra">${ICONS[kind]}${valueText(hass, measurement)}</span>`;
}

const chipOf = ({ hass, station }) => (station.water.stale ? '' : stageChip(hass, station.stage));
const moving = ({ hass, station }) => markup`<span class="movement">${movement(hass, station)}</span>`;
const time = ({ hass, station }) =>
  markup`<span class="when">${ICONS.clock}${readingTime(hass, station.water)}</span>`;

function extras(tile) {
  const { temperature, flow } = tile.station;
  return [extra(tile, 'temperature', temperature), extra(tile, 'flow', flow)].filter(Boolean);
}

function stripWords(tile) {
  return markup`<span class="words">${nameLine(tile)}
    <span class="row">${levelText(tile)}${isSmall(tile) ? '' : moving(tile)}${chipOf(tile)}</span></span>`;
}

function smallWords(tile) {
  const chip = chipOf(tile);
  return markup`<span class="words">${nameLine(tile)}${levelText(tile)}
    <span class="row">${moving(tile)}</span>${chip}${extras(tile).slice(0, chip ? 1 : 2)}</span>${time(tile)}`;
}

/** All the words over a picture with room for them. */
export function fullWords(tile) {
  return markup`<span class="words">${nameLine(tile)}
    <span class="row">${levelText(tile)}<span>${extras(tile)}</span></span>
    <span class="row">${moving(tile)}${chipOf(tile)}</span></span>${time(tile)}`;
}

function wordsOf(tile) {
  if (isStrip(tile)) return stripWords(tile);
  return isSmall(tile) ? smallWords(tile) : fullWords(tile);
}

/**
 * A strip has one row for everything, and the stage matters more than the trend. It is
 * measured, as a phone can make all text larger than the stylesheet says.
 */
function keepRowInRoom(button) {
  const row = button.querySelector('.row');
  if (row.scrollWidth > row.clientWidth) button.classList.add('tight');
}

/** The level gives way to what is measured beside it, so that nothing lies on the staff. */
export function keepMeasurementsInRoom(button) {
  const row = button.querySelector('.row');
  if (row.scrollWidth > row.clientWidth) button.classList.add('narrow');
}

/** A small picture on a phone has little beside the staff: all its words get smaller alike. */
function keepOffTheStaff(button) {
  fitLevel(button);
  button.style.setProperty('--now-scale', fitting(button.querySelector('.words')));
}

export const picture = {
  name: 'whole',
  classes: (tile) => [isSmall(tile) && 'small', isStrip(tile) && 'strip'].filter(Boolean),
  draw: (tile) => markup`<span class="picture">${riverScene(tile)}</span>${wordsOf(tile)}`,
  settle(button, tile) {
    if (isStrip(tile)) keepRowInRoom(button);
    else if (isSmall(tile)) keepOffTheStaff(button);
    else keepMeasurementsInRoom(button);
  },
};
