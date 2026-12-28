/** The list card: several rivers, a line each, on a card in the dashboard's own colours. */

import { CardElement } from './card-element.js';
import { listForm } from './card-form.js';
import { readHistory, recentSeries } from './data/history.js';
import { readStation, stationDevices, stationStates } from './data/station.js';
import { openGauge } from './gauge.js';
import { fill, markup, trusted } from './markup.js';
import { STAGE_COLOURS } from './scene/stages.js';
import { sparkline } from './scene/sparkline.js';
import { movement, readingTime, spokenStation, stageChip, valueText } from './station-words.js';
import { BASE_STYLES } from './styles.js';
import { word } from './words.js';

export const LIST_CARD = 'water-levels-list-card';

const HOURS = 24;
const READINGS = 49;

const STYLES = `
  ${BASE_STYLES}
  :host { --river: #0b6e86; height: 100%; }
  :host([dark]) { --river: #5fc3dc; }
  ha-card { height: 100%; padding: 16px; overflow: auto; container-type: inline-size; font-family: var(--river-body); }
  h2 { margin: 0 0 6px; font-size: 17px; font-weight: 600; }
  h2:empty { display: none; }
  .line {
    position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 86px auto; gap: 12px;
    align-items: center; width: 100%; min-height: 62px; padding-inline-start: 12px; font-size: 16px;
  }
  .line::before {
    content: ''; position: absolute; inset-block: 10px; inset-inline-start: 0; width: 4px;
    border-radius: 2px; background: var(--stage);
  }
  .who { display: grid; gap: 2px; }
  .name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .now { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; white-space: pre-wrap; color: var(--secondary-text-color); font-size: 14px; }
  .now .icon { width: 15px; height: 15px; }
  .now .chip { align-self: center; padding: 0 8px; font-size: 13px; }
  .movement { display: flex; align-items: center; gap: 4px; }
  .spark { width: 100%; color: var(--stage); }
  .level { min-width: 66px; font: 700 25px/1 var(--river-figures); text-align: end; white-space: nowrap; }
  .old .level { color: var(--secondary-text-color); }
  .message { padding: 0; }
  @container (max-width: 330px) {
    .line { grid-template-columns: minmax(0, 1fr) 56px auto; gap: 8px; }
    .level { min-width: 64px; }
  }
  @container (max-width: 240px) {
    .line { grid-template-columns: minmax(0, 1fr) auto; }
    .spark { display: none; }
  }
`;

function colourOf({ water, stage }) {
  if (water.stale) return 'var(--disabled-text-color, #7f8c91)';
  return STAGE_COLOURS[stage]?.fill ?? 'var(--river)';
}

/** Under the name: where the river is going, or since when its gauge has said nothing. */
function nowWords(hass, station) {
  if (station.water.stale) return markup`${movement(hass, station)}, ${readingTime(hass, station.water)}`;
  return markup`<span class="movement">${movement(hass, station)}</span>${stageChip(hass, station.stage)}`;
}

function line(hass, station, { points, index }) {
  const { water, leastSpan } = station;
  const series = recentSeries(points, water.value ?? 0, { hours: HOURS, count: READINGS });
  return markup`<button class="line${water.stale ? ' old' : ''}" type="button" data-device="${station.id}"
      style="--stage:${colourOf(station)}" aria-label="${spokenStation(hass, station)}">
    <span class="who"><span class="name">${station.name}</span><span class="now">${nowWords(hass, station)}</span></span>
    ${sparkline(series, { id: `spark-${index}`, leastSpan })}
    <span class="level">${valueText(hass, water)}</span></button>`;
}

export class ListCard extends CardElement {
  #config;
  #stations = [];
  #points = {};
  #gauge;

  static getConfigForm() {
    return listForm();
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    if (config.devices && !Array.isArray(config.devices)) throw new Error('devices is a list');
    this.#config = config;
    this.redraw();
  }

  getCardSize() {
    return 1 + this.#stations.length;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  /** Those chosen, in their order, or every station by name. */
  #devices(hass) {
    const chosen = this.#config?.devices ?? [];
    return chosen.length ? chosen : stationDevices(hass);
  }

  statesShown(hass) {
    return this.#devices(hass).flatMap((device) => stationStates(hass, device));
  }

  isReady() {
    return Boolean(this.#config);
  }

  draw() {
    const { hass } = this;
    this.#prepare();
    if (this.#gauge?.isConnected) this.#gauge.hass = hass;
    this.toggleAttribute('dark', hass.themes?.darkMode === true);
    this.#stations = this.#devices(hass)
      .map((device) => readStation(hass, device))
      .filter(Boolean);
    this.#drawLines();
    this.#loadHistory();
  }

  #prepare() {
    if (this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(STYLES)}</style>
      <ha-card><h2></h2><div class="lines"></div></ha-card>`;
    this.shadowRoot.querySelector('.lines').addEventListener('click', ({ target }) => {
      const device = target.closest('[data-device]')?.dataset.device;
      if (device) this.#gauge = openGauge(this, { device });
    });
  }

  #drawLines() {
    const { hass } = this;
    const lines = this.#stations.map((station, index) =>
      line(hass, station, { index, points: this.#points[station.water.entityId] }),
    );
    const empty = markup`<span class="message">${word(hass, 'no_stations')}</span>`;
    fill(this.shadowRoot.querySelector('h2'), markup`${this.#config.title}`);
    fill(this.shadowRoot.querySelector('.lines'), lines.length ? lines : empty);
  }

  async #loadHistory() {
    const sensors = this.#stations.map((station) => station.water.entityId);
    if (!sensors.length) return;
    try {
      const points = await readHistory(this.hass, sensors, HOURS);
      if (points === this.#points) return;
      this.#points = points;
      this.#drawLines();
    } catch {
      // Without the recorder the lines are level
    }
  }
}
