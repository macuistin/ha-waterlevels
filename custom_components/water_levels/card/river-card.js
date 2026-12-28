/** The river card: one station as a picture, at whatever size the dashboard gives it. */

import { CardElement } from './card-element.js';
import { riverForm } from './card-form.js';
import { readHistory, recentSeries } from './data/history.js';
import { numberText } from './data/number-text.js';
import { deviceOfEntity, readStation, stationDevices, stationStates } from './data/station.js';
import { openGauge } from './gauge.js';
import { ICONS } from './icons.js';
import { markup, trusted } from './markup.js';
import { lightAt } from './scene/daylight.js';
import { riverScene } from './scene/river-scene.js';
import { movement, readingTime, spokenStation, stageChip, valueText } from './station-words.js';
import { BASE_STYLES } from './styles.js';
import { word } from './words.js';

export const RIVER_CARD = 'water-levels-river-card';

const HOURS = 24;
const READINGS = 49;
/** The shapes a card can have, by the room it is given, in pixels. */
const SMALL_WIDTH = 260;
const STRIP_HEIGHT = 130;

const STYLES = `
  ${BASE_STYLES}
  :host { height: 100%; }
  ha-card {
    height: 200px; transition: none; overflow: hidden; border: 0; position: relative;
    background: #0f5c76; color: #fff;
  }
  :host([fills]) ha-card { height: 100%; }
  .river { position: absolute; inset: 0; width: 100%; height: 100%; font-weight: 600; }
  .picture svg { position: absolute; inset: 0; display: block; }
  .words {
    position: absolute; inset-block-start: 14px; inset-inline-start: 18px; max-width: calc(100% - 96px);
    display: flex; flex-direction: column; gap: 3px; font-size: 16px; line-height: 1.35;
  }
  .name { font-size: 17px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .row, .extra, .when { display: flex; align-items: center; gap: 6px; white-space: nowrap; }
  .row { gap: 12px; }
  .row .chip { align-self: center; }
  .movement { display: flex; align-items: center; gap: 6px; }
  .level { font: 700 46px/1 var(--river-figures); white-space: nowrap; }
  .extra { font-size: 15px; }
  .when { position: absolute; inset-block-end: 12px; inset-inline-start: 18px; font-size: 14px; }
  .small .words { inset-block-start: 12px; inset-inline-start: 14px; max-width: calc(100% - 66px); }
  .small .name, .small .extra, .small .row { font-size: 14px; }
  .small .level { font-size: 36px; }
  .small .when { inset-inline-start: 14px; }
  .strip .words { inset-block: 0; justify-content: center; gap: 0; }
  .strip .level { font-size: 32px; }
  .strip .row > * { flex: none; }
  .tight .movement { display: none; }
  .message { color: #fff; }
`;

export class RiverCard extends CardElement {
  #config;
  #station;
  #points;
  #gauge;

  static getConfigForm() {
    return riverForm();
  }

  static getStubConfig(hass) {
    return { device: stationDevices(hass)[0] ?? '' };
  }

  setConfig(config) {
    if (!config.device) throw new Error('Choose a station (device)');
    if (config.device !== this.#config?.device) this.#points = undefined;
    this.#config = config;
    this.redraw();
  }

  /** The sections view says how tall a card is. Elsewhere it has a height of its own. */
  set layout(layout) {
    this.toggleAttribute('fills', layout === 'grid');
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, rows: 4, min_columns: 6, min_rows: 2 };
  }

  statesShown(hass) {
    return this.#config ? stationStates(hass, this.#config.device) : [];
  }

  isReady() {
    return Boolean(this.#config);
  }

  draw() {
    this.#prepare();
    if (this.#gauge?.isConnected) this.#gauge.hass = this.hass;
    this.#station = readStation(this.hass, this.#config.device);
    if (!this.#station) {
      this.#button.innerHTML = markup`<span class="message">${word(this.hass, 'no_station')}</span>`;
      return;
    }
    this.#loadHistory();
    this.#drawStation();
  }

  get #button() {
    return this.shadowRoot.querySelector('button');
  }

  /** The button stays while what is in it is drawn again, so it keeps the focus. */
  #prepare() {
    if (this.#button) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(STYLES)}</style>
      <ha-card><button class="river" type="button"></button></ha-card>`;
    this.#button.addEventListener('click', () => this.#open());
    // It can change while the card itself does not, as when a dashboard says it fills its place
    this.watchSizeOf(this.shadowRoot.querySelector('ha-card'));
  }

  #open() {
    if (this.#station) this.#gauge = openGauge(this, this.#config);
  }

  async #loadHistory() {
    const { device } = this.#config;
    const { entityId } = this.#station.water;
    try {
      const points = (await readHistory(this.hass, [entityId], HOURS))[entityId];
      if (points === this.#points || device !== this.#config.device) return;
      this.#points = points;
      this.#drawStation();
    } catch {
      // Without the recorder there is no past to draw: the river is shown at today's level
    }
  }

  #drawStation() {
    const { hass } = this;
    const station = this.#named(this.#station);
    const button = this.#button;
    // Not its bounding box: the card editor grows into place, and the box is that of the moment
    const { offsetWidth: width, offsetHeight: height } = this.shadowRoot.querySelector('ha-card');
    if (!width || !height) return;
    const small = width < SMALL_WIDTH;
    const strip = height < STRIP_HEIGHT;
    button.className = `river${small ? ' small' : ''}${strip ? ' strip' : ''}`;
    button.setAttribute('aria-label', spokenStation(hass, station));
    button.innerHTML = markup`<span class="picture">${this.#picture(station, { width, height })}</span>
      ${this.#words(station, { small, strip })}`;
    if (strip) this.#keepRowInRoom(button);
  }

  /**
   * A strip has one row for everything, and the stage matters more than the trend. It is
   * measured, as a phone can make all text larger than the stylesheet says.
   */
  #keepRowInRoom(button) {
    const row = button.querySelector('.row');
    if (row.scrollWidth > row.clientWidth) button.classList.add('tight');
  }

  #named(station) {
    return { ...station, name: this.#config.name || station.name };
  }

  #picture(station, size) {
    const { value = 0, stale } = station.water;
    return riverScene({
      size,
      station,
      series: recentSeries(this.#points, value, { hours: HOURS, count: READINGS }),
      light: lightAt(station, Date.now(), { faded: stale || station.water.value === undefined }),
      numberText: (number, decimals) => numberText(this.hass, number, decimals),
    });
  }

  #words(station, { small, strip }) {
    const { hass } = this;
    const extras = [
      station.temperature && this.#extra('temperature', station.temperature),
      station.flow && this.#extra('flow', station.flow),
    ].filter(Boolean);
    const level = markup`<span class="level">${valueText(hass, station.water)}</span>`;
    const moving = markup`<span class="movement">${movement(hass, station)}</span>`;
    const chip = station.water.stale ? '' : stageChip(hass, station.stage);
    if (strip) {
      return markup`<span class="words"><span class="name">${station.name}</span>
        <span class="row">${level}${small ? '' : moving}${chip}</span></span>`;
    }
    const time = markup`<span class="when">${ICONS.clock}${readingTime(hass, station.water)}</span>`;
    if (small) {
      return markup`<span class="words"><span class="name">${station.name}</span>${level}
        <span class="row">${moving}</span>${chip}${extras.slice(0, chip ? 1 : 2)}</span>${time}`;
    }
    return markup`<span class="words"><span class="name">${station.name}</span>
      <span class="row">${level}<span>${extras}</span></span>
      <span class="row">${moving}${chip}</span></span>${time}`;
  }

  #extra(kind, measurement) {
    if (measurement.value === undefined) return '';
    return markup`<span class="extra">${ICONS[kind]}${valueText(this.hass, measurement)}</span>`;
  }
}

/** For Home Assistant's card picker: this card for an entity of one of our stations. */
export function riverCardFor(hass, entityId) {
  const device = deviceOfEntity(hass, entityId);
  return device ? { config: { type: `custom:${RIVER_CARD}`, device } } : null;
}
