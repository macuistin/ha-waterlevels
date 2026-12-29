/** The settings of a river card: Home Assistant's own form for the station, and our sizes. */

import { RIVER, labelOf } from './card-form.js';
import { fill, markup, trusted } from './markup.js';
import { SIZE_STYLES, sizeChoice } from './size-choice.js';
import { BASE_STYLES } from './styles.js';
import { SIZES, sizeOfCard } from './tile/sizes.js';

export const RIVER_EDITOR = 'water-levels-river-editor';

const STYLES = `
  ${BASE_STYLES}
  :host { font-family: inherit; color: var(--primary-text-color); }
  ha-form { display: block; margin-block-end: 20px; }
  ${SIZE_STYLES}
`;

export class RiverEditor extends HTMLElement {
  #hass;
  #config;

  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
  }

  set hass(hass) {
    this.#hass = hass;
    this.#draw();
  }

  setConfig(config) {
    this.#config = config;
    this.#draw();
  }

  #draw() {
    if (!this.#hass || !this.#config) return;
    this.#prepare();
    const form = this.shadowRoot.querySelector('ha-form');
    const { device, name } = this.#config;
    Object.assign(form, {
      hass: this.#hass,
      data: { device, name },
      schema: RIVER,
      computeLabel: (field) => labelOf(this.#hass, field),
    });
    fill(this.shadowRoot.querySelector('.size'), sizeChoice(this.#hass, sizeOfCard(this.#config)));
  }

  #prepare() {
    if (this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML = markup`<style>${trusted(STYLES)}</style><ha-form></ha-form><div class="size"></div>`;
    this.shadowRoot.querySelector('ha-form').addEventListener('value-changed', (event) => {
      event.stopPropagation();
      this.#change(event.detail.value);
    });
    this.shadowRoot.querySelector('.size').addEventListener('click', ({ target }) => {
      const name = target.closest('[data-size]')?.dataset.size;
      if (name) this.#choose(SIZES.find((size) => size.name === name));
    });
  }

  /** Kept where the Layout tab keeps it, so that there is one size and both show it. */
  #choose({ columns, rows }) {
    this.#change({ grid_options: { ...this.#config.grid_options, columns, rows } });
  }

  #change(values) {
    const detail = { config: { ...this.#config, ...values } };
    this.dispatchEvent(new CustomEvent('config-changed', { detail, bubbles: true, composed: true }));
  }
}

/** Home Assistant loads its form with the first editor that has one, so ask for such an editor. */
async function loadForm() {
  if (customElements.get('ha-form')) return;
  const helpers = await window.loadCardHelpers?.();
  const button = await helpers?.createCardElement({ type: 'button' });
  await button?.constructor.getConfigElement?.();
}

export async function newRiverEditor() {
  await loadForm();
  return document.createElement(RIVER_EDITOR);
}
