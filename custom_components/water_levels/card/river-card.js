/** The river card: one station as a picture, at whatever size the dashboard gives it. */

import { CardElement } from './card-element.js';
import { readHistory } from './data/history.js';
import { deviceOfEntity, readStation, stationDevices, stationStates } from './data/station.js';
import { newRiverEditor } from './river-editor.js';
import { openGauge } from './gauge.js';
import { markup, trusted } from './markup.js';
import { spokenStation } from './station-words.js';
import { layoutFor } from './tile/layouts.js';
import { DEFAULT_SIZE, LEAST_SIZE, heightOfRows } from './tile/sizes.js';
import { TILE_STYLES } from './tile/styles.js';
import { HOURS, newTile } from './tile/tile.js';
import { word } from './words.js';

export const RIVER_CARD = 'water-levels-river-card';

export class RiverCard extends CardElement {
  #config;
  #station;
  #points;
  #gauge;
  #isInGrid = false;

  static getConfigElement() {
    return newRiverEditor();
  }

  static getStubConfig(hass) {
    return { device: stationDevices(hass)[0] ?? '' };
  }

  setConfig(config) {
    if (!config.device) throw new Error('Choose a station (device)');
    if (config.device !== this.#config?.device) this.#points = undefined;
    this.#config = config;
    this.#takeHeight();
    this.redraw();
  }

  /** The sections view says how tall a card is. Elsewhere it has the height of its chosen rows. */
  set layout(layout) {
    this.#isInGrid = layout === 'grid';
    this.#takeHeight();
  }

  get #rows() {
    return this.#config?.grid_options?.rows;
  }

  /** A row of automatic height is as high as the card, so a card that filled it would be gone. */
  #takeHeight() {
    this.toggleAttribute('fills', this.#isInGrid && this.#rows !== 'auto');
    const height = heightOfRows(this.#rows);
    if (height) this.style.setProperty('--tile-height', `${height}px`);
    else this.style.removeProperty('--tile-height');
  }

  /** In units of 50 pixels, for a view that spreads its cards over columns. */
  getCardSize() {
    return Math.ceil((heightOfRows(this.#rows) ?? 200) / 50);
  }

  getGridOptions() {
    return { ...DEFAULT_SIZE, ...LEAST_SIZE };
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

  /** One function for every draw, so a file awaited is asked to call back once. */
  #drawingRead = () => this.#station && this.#drawStation();

  get #button() {
    return this.shadowRoot.querySelector('button');
  }

  /** The button stays while what is in it is drawn again, so it keeps the focus. */
  #prepare() {
    if (this.#button) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(TILE_STYLES)}</style>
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
    const size = { width, height };
    const tile = newTile({ hass, station, points: this.#points, size, whenRead: this.#drawingRead });
    const layout = layoutFor(size);
    this.toggleAttribute('dark', hass.themes?.darkMode === true);
    this.toggleAttribute('plain', layout.isPlain === true);
    button.className = ['river', layout.name, ...(layout.classes?.(tile) ?? [])].join(' ');
    for (const scale of ['--level-scale', '--now-scale']) button.style.removeProperty(scale);
    button.setAttribute('aria-label', spokenStation(hass, station));
    button.innerHTML = layout.draw(tile);
    layout.settle?.(button, tile);
  }

  #named(station) {
    return { ...station, name: this.#config.name || station.name };
  }
}

/** For Home Assistant's card picker: this card for an entity of one of our stations. */
export function riverCardFor(hass, entityId) {
  const device = deviceOfEntity(hass, entityId);
  return device ? { config: { type: `custom:${RIVER_CARD}`, device } } : null;
}
