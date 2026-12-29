/** The river card where there is room for more: the staff with its levels named, and a chart. */

import { spanText, timeText } from '../data/number-text.js';
import { fill, markup } from '../markup.js';
import { gaugeScene, roomForWords } from '../scene/gauge-scene.js';
import { levelChart } from '../scene/level-chart.js';
import { riverScene } from '../scene/river-scene.js';
import { dayChange, nextLevel, besideTypical } from '../station-facts.js';
import { movement, stageChip } from '../station-words.js';
import { WordsRoom } from '../words-room.js';
import { word } from '../words.js';
import { fullWords, keepMeasurementsInRoom } from './picture.js';
import { HOURS, fitLevel, levelText, nameLine } from './tile.js';

const DAY = HOURS * 3_600_000;

function words(tile) {
  const { hass, station } = tile;
  const chip = station.water.stale ? '' : stageChip(hass, station.stage);
  return markup`<span class="words">${nameLine(tile)}${levelText(tile)}
    <span class="row"><span class="movement">${movement(hass, station)}</span>${chip}</span></span>`;
}

/** The river at its level now, beside the staff with the names of the levels. */
function staffPicture(tile, size, options) {
  const { station, series } = tile;
  return {
    ...tile,
    ...options,
    size,
    value: station.water.value ?? 0,
    stage: station.stage,
    values: series.map((reading) => reading.value),
  };
}

const sizeOf = ({ offsetWidth: width, offsetHeight: height }) => ({ width, height });

/** A dashboard that is still opening has parts with no size. The card draws again once they have one. */
const hasRoom = ({ width, height }) => width > 0 && height > 0;

/** Between the words and the top of the staff, in pixels. */
const BELOW_WORDS = 26;

export const tall = {
  name: 'tall',
  draw: (tile) => markup`<span class="picture"></span>${words(tile)}`,
  /** The staff starts below the words, however large the phone makes them. */
  settle(button, tile) {
    fitLevel(button);
    const written = button.querySelector('.words');
    const top = written.offsetTop + written.offsetHeight + BELOW_WORDS;
    fill(button.querySelector('.picture'), gaugeScene(staffPicture(tile, tile.size, { top })));
  },
};

function facts({ hass, station, series, hasHistory }) {
  if (station.water.stale || station.water.value === undefined) return '';
  const known = [
    nextLevel(hass, station)?.text,
    hasHistory && dayChange(hass, station, series[0].value),
    besideTypical(hass, station)?.text,
  ].filter(Boolean);
  return known.length ? markup`<span class="facts">${known.map((text) => markup`<span>${text}</span>`)}</span>` : '';
}

const chartPanel = (tile) => markup`<span class="panel">${facts(tile)}<span class="history"></span></span>`;

function drawChart(button, tile) {
  const history = button.querySelector('.history');
  const { hass, station, series, hasHistory, numberText, nameOf } = tile;
  const size = sizeOf(history);
  if (!hasHistory || !hasRoom(size)) return;
  const now = series.at(-1);
  const chart = levelChart({
    size,
    station,
    points: series,
    span: { from: now.time - DAY, to: now.time },
    marked: now,
    text: {
      label: `${station.name}, ${spanText(hass, HOURS, 'hour')}`,
      number: numberText,
      nameOf,
      typical: word(hass, 'typical'),
      time: (time) => timeText(hass, time, time),
    },
  });
  fill(history, chart);
}

export const large = {
  name: 'large',
  draw: (tile) => markup`<span class="scene"><span class="picture"></span>${fullWords(tile)}</span>${chartPanel(tile)}`,
  settle(button, tile) {
    const size = sizeOf(button.querySelector('.scene'));
    if (!hasRoom(size)) return;
    fill(button.querySelector('.picture'), riverScene({ ...tile, size }));
    keepMeasurementsInRoom(button);
    drawChart(button, tile);
  },
};

/** The words of a wall tile reach further down than those of the full gauge. */
const WALL_WORDS_REACH = 215;

export const wall = {
  name: 'wall',
  draw: (tile) => markup`<span class="scene"><span class="picture"></span>${words(tile)}</span>${chartPanel(tile)}`,
  settle(button, tile) {
    const scene = button.querySelector('.scene');
    const size = sizeOf(scene);
    if (!hasRoom(size)) return;
    const drawn = staffPicture(tile, size);
    fill(button.querySelector('.picture'), gaugeScene(drawn));
    new WordsRoom().fit(scene, roomForWords({ ...drawn, reach: WALL_WORDS_REACH }));
    drawChart(button, tile);
  },
};
