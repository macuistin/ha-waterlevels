/** The sizes of a river card to choose from, each as a small picture of its place in a section. */

import { markup } from './markup.js';
import { SIZES, columnsOf } from './tile/sizes.js';
import { word } from './words.js';

/** The picture of a section: twelve columns wide and as high as the highest size. */
const COLUMN = 5;
const ROW = 6;
const SECTION = { width: 12 * COLUMN, height: 10 * ROW };
/** From this height a tile draws the staff, and from this one a chart below the river. */
const ROWS_WITH_STAFF = 4;
const ROWS_WITH_CHART = 8;

function chartOf({ width, height }) {
  const top = height * 0.5;
  return markup`<path class="panel" d="M1 ${top}H${width - 1}V${height - 1}H1Z"/>
    <path class="trace" d="M5 ${height - 7}L${width * 0.4} ${height - 9}L${width * 0.65} ${top + 8}H${width - 5}"/>`;
}

function tilePicture(size) {
  const width = columnsOf(size) * COLUMN;
  const height = size.rows * ROW;
  const hasChart = size.rows >= ROWS_WITH_CHART;
  const river = hasChart ? height * 0.5 : height;
  const surface = river * 0.6;
  return markup`<svg viewBox="0 0 ${SECTION.width} ${SECTION.height}" width="${SECTION.width}" height="${SECTION.height}" aria-hidden="true">
    <rect class="section" x=".5" y=".5" width="${SECTION.width - 1}" height="${SECTION.height - 1}" rx="3"/>
    <rect class="tile" width="${width}" height="${height}" rx="2.500"/>
    <path class="water" d="M0 ${surface}Q${width / 4} ${surface - 3} ${width / 2} ${surface}T${width} ${surface}V${river - 1}H0Z"/>
    ${size.rows >= ROWS_WITH_STAFF ? markup`<rect class="staff" x="${width - 9}" y="3" width="5" height="${river - 5}"/>` : ''}
    ${hasChart ? chartOf({ width, height }) : ''}
  </svg>`;
}

export function sizeChoice(hass, chosen) {
  return markup`<span class="label" id="size">${word(hass, 'size')}</span>
    <div class="sizes" role="group" aria-labelledby="size">
      ${SIZES.map((size) => markup`<button type="button" data-size="${size.name}" aria-pressed="${size.name === chosen}">
        ${tilePicture(size)}<span>${word(hass, `size_${size.name}`)}</span></button>`)}
    </div>
    <p class="hint">${word(hass, 'size_hint')}</p>`;
}

export const SIZE_STYLES = `
  .label { font-size: 14px; font-weight: 500; }
  .sizes { display: grid; grid-template-columns: repeat(auto-fill, minmax(84px, 1fr)); gap: 8px; margin-block: 8px; }
  .sizes button {
    display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 10px 4px 8px;
    border: 1px solid var(--divider-color); border-radius: 10px; font-size: 13px; text-align: center;
  }
  .sizes button[aria-pressed='true'] { border-color: var(--primary-color); box-shadow: inset 0 0 0 1px var(--primary-color); font-weight: 600; }
  .section { fill: none; stroke: var(--divider-color); stroke-dasharray: 2 2; }
  .tile { fill: #0f5c76; }
  .water { fill: #5fc3dc; opacity: .7; }
  .staff { fill: #fff; }
  .panel { fill: var(--card-background-color, #fff); stroke: #0f5c76; stroke-width: 2; }
  .trace { fill: none; stroke: #0f5c76; stroke-width: 1.5; }
  .hint { margin: 0; font-size: 12px; color: var(--secondary-text-color); }
`;
