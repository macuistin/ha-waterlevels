/** The list card: several rivers, a line each, on a card in the dashboard's own colours. */

import { CardElement } from './card-element.js';
import { listForm } from './card-form.js';
import { stationDevices, stationStates } from './data/station.js';
import { openGauge } from './gauge.js';
import { fill, markup, trusted } from './markup.js';
import { LINE_STYLES, StationLines } from './station-lines.js';
import { BASE_STYLES } from './styles.js';

export const LIST_CARD = 'water-levels-list-card';

const STYLES = `
  ${BASE_STYLES}
  :host { --river: #0b6e86; height: 100%; }
  :host([dark]) { --river: #5fc3dc; }
  ha-card { height: 100%; padding: 16px; overflow: auto; container-type: inline-size; font-family: var(--river-body); }
  h2 { margin: 0 0 6px; font-size: 17px; font-weight: 600; }
  h2:empty { display: none; }
  .message { padding: 0; }
  ${LINE_STYLES}
`;

export class ListCard extends CardElement {
  #config;
  #lines;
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
    return 1 + (this.#lines?.count ?? 0);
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
    fill(this.shadowRoot.querySelector('h2'), markup`${this.#config.title}`);
    this.#lines.show(hass, this.#devices(hass));
  }

  #prepare() {
    if (this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(STYLES)}</style>
      <ha-card><h2></h2><div class="lines"></div></ha-card>`;
    const lines = this.shadowRoot.querySelector('.lines');
    this.#lines = new StationLines(lines);
    lines.addEventListener('click', ({ target }) => {
      const device = target.closest('[data-device]')?.dataset.device;
      if (device) this.#gauge = openGauge(this, { device });
    });
  }
}
