/** The chart of the full gauge: readings over time, with the station's levels as lines. */

import { markup } from '../markup.js';
import { smoothPath } from './curve.js';
import { levelScale, spreadOut, stepFor } from './scale.js';
import { STAGE_COLOURS } from './stages.js';
import { nameTag } from './tag.js';

const LEFT = 44;
const RIGHT = 10;
const TOP = 6;
const BELOW = 28;
const GRID_SPACING = 34;
const MOST_TIMES = 4;
/** The room of one letter of a time where a phone enlarges the text, and between two times. */
const TIME_LETTER = 8;
const BETWEEN_TIMES = 12;
const TAG = { fontSize: 12.5, gap: 22 };

function gridDecimals(step) {
  if (step < 0.1) return 2;
  return step < 5 ? 1 : 0;
}

function grid(scale, { width, numberText }) {
  const step = stepFor(scale, GRID_SPACING);
  const first = Math.ceil(scale.low / step);
  const count = Math.max(Math.floor(scale.high / step) - first + 1, 0);
  return Array.from({ length: count }, (_, i) => (first + i) * step).map((value) => {
    const y = scale.y(value);
    return markup`<path class="grid" d="M${LEFT} ${y}H${width - RIGHT}"/>
      <text x="${LEFT - 8}" y="${y + 4}" text-anchor="end">${numberText(value, gridDecimals(step))}</text>`;
  });
}

function levelLines(levels, scale, width) {
  return levels.map(
    ({ name, value }) => markup`<path d="M${LEFT} ${scale.y(value)}H${width - RIGHT}" stroke="${STAGE_COLOURS[name].fill}" stroke-width="2"/>`,
  );
}

function levelNames(levels, scale, nameOf) {
  const heights = levels.map((level) => scale.y(level.value));
  const places = spreadOut(heights, TAG.gap, { top: TOP + TAG.gap / 2, bottom: scale.bottom - TAG.gap / 2 });
  return levels.map(({ name }, i) =>
    nameTag({ x: LEFT + 6, y: places[i], text: nameOf(name), name, fontSize: TAG.fontSize }));
}

/** Its name goes on the side of the line that the river is not on. */
function typicalLine(typical, scale, { width, typicalWord, latest }) {
  if (typical === undefined) return '';
  const y = scale.y(typical);
  return markup`<path class="typical" d="M${LEFT} ${y}H${width - RIGHT}"/>
    <text x="${width - RIGHT}" y="${latest < typical ? y - 7 : y + 15}" text-anchor="end">${typicalWord}</text>`;
}

function anchorOf(i, count) {
  if (i === 0) return 'start';
  return i === count - 1 ? 'end' : 'middle';
}

/** As many times as there is room for, the first and the last always among them. */
function times({ from, to }, { width, height, x, timeLabel }) {
  const needed = timeLabel(to).length * TIME_LETTER + BETWEEN_TIMES;
  const count = Math.max(2, Math.min(MOST_TIMES, Math.floor((width - LEFT - RIGHT) / needed)));
  return Array.from({ length: count }, (_, i) => {
    const time = from + ((to - from) * i) / (count - 1);
    return markup`<text x="${x(time)}" y="${height - 6}" text-anchor="${anchorOf(i, count)}">${timeLabel(time)}</text>`;
  });
}

/**
 * `points` are the readings from `span.from` to `span.to`, and `marked` the one with a dot.
 * `text` has how to write numbers, times and names, and the chart's words for a reader.
 */
export function levelChart({ size, station, points, span, marked, text }) {
  const { width, height } = size;
  const { levels, typical, leastSpan } = station;
  const values = [...points, ...levels].map((point) => point.value);
  if (typical !== undefined) values.push(typical);
  const scale = levelScale(values, { top: TOP, bottom: height - BELOW, least: leastSpan });
  const x = (time) =>
    LEFT + ((time - span.from) / (span.to - span.from)) * (width - LEFT - RIGHT);
  const line = smoothPath(points.map((point) => [x(point.time), scale.y(point.value)]));
  return markup`<svg class="chart" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}"
      role="img" aria-label="${text.label}">
    ${grid(scale, { width, numberText: text.number })}
    ${typicalLine(typical, scale, { width, typicalWord: text.typical, latest: points.at(-1).value })}
    ${levelLines(levels, scale, width)}
    <path class="curve" d="${line}"/>
    ${levelNames(levels, scale, text.nameOf)}
    <circle class="marker" cx="${x(marked.time)}" cy="${scale.y(marked.value)}" r="5"/>
    ${times(span, { width, height, x, timeLabel: text.time })}
  </svg>`;
}
