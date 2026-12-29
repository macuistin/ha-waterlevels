/** The badge: a river's level in the row at the top of a dashboard. A tap opens its full gauge. */

import { CardElement } from './card-element.js';
import { badgeForm } from './card-form.js';
import { readStation, stationDevices, stationStates } from './data/station.js';
import { openGauge } from './gauge.js';
import { ICONS } from './icons.js';
import { fill, markup, trusted } from './markup.js';
import { STAGE_COLOURS, stageColour } from './scene/stages.js';
import { spokenStation, valueText, warningSign } from './station-words.js';
import { BASE_STYLES } from './styles.js';
import { word } from './words.js';

export const BADGE = 'water-levels-badge';

const CALM_INK = 'var(--card-background-color, #fff)';

/** As high and as round as Home Assistant's own badges, with its colours. */
const STYLES = `
  ${BASE_STYLES}
  :host { --river: #0b6e86; }
  :host([dark]) { --river: #5fc3dc; }
  .badge {
    display: flex; align-items: center; gap: 8px; height: var(--ha-badge-size, 36px); max-width: 100%;
    padding: 0 14px 0 5px; border-radius: 99px; border: 1px solid var(--ha-card-border-color, var(--divider-color));
    background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color);
  }
  .trend { flex: none; display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; }
  .words { display: grid; line-height: 1.15; }
  .name { font-size: 11px; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .level { font: 700 16px/1.1 var(--river-figures); white-space: nowrap; }
`;

export class RiverBadge extends CardElement {
  #config;
  #station;
  #gauge;

  static getConfigForm() {
    return badgeForm();
  }

  static getStubConfig(hass) {
    return { device: stationDevices(hass)[0] ?? '' };
  }

  setConfig(config) {
    if (!config.device) throw new Error('Choose a station (device)');
    this.#config = config;
    this.redraw();
  }

  statesShown(hass) {
    return this.#config ? stationStates(hass, this.#config.device) : [];
  }

  isReady() {
    return Boolean(this.#config);
  }

  draw() {
    const { hass } = this;
    this.#prepare();
    if (this.#gauge?.isConnected) this.#gauge.hass = hass;
    this.toggleAttribute('dark', hass.themes?.darkMode === true);
    this.#station = readStation(hass, this.#config.device);
    const button = this.shadowRoot.querySelector('button');
    if (!this.#station) {
      fill(button, markup`<span class="name">${word(hass, 'no_station')}</span>`);
      return;
    }
    const station = { ...this.#station, name: this.#config.name || this.#station.name };
    button.setAttribute('aria-label', spokenStation(hass, station));
    fill(button, this.#words(station));
  }

  #words(station) {
    const { stage, trend, water } = station;
    const colours = `background:${stageColour(station, 'var(--river)')};color:${STAGE_COLOURS[stage]?.ink ?? CALM_INK}`;
    return markup`<span class="trend" style="${colours}">${water.stale ? ICONS.clock : (ICONS[trend] ?? ICONS.flow)}</span>
      <span class="words"><span class="name">${warningSign(station)}${station.name}</span><span class="level">${valueText(this.hass, water)}</span></span>`;
  }

  #prepare() {
    if (this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(STYLES)}</style><button class="badge" type="button"></button>`;
    this.shadowRoot.querySelector('button').addEventListener('click', () => {
      if (this.#station) this.#gauge = openGauge(this, this.#config);
    });
  }
}
