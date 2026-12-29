/** What every card of ours does: it draws again when its rivers, its size or the time change. */

import { NewerCards } from './newer-cards.js';

/** The light and "12 minutes ago" move on even where no reading comes. */
const REDRAW_EVERY = 5 * 60_000;

/** One for the page, whatever the number of cards on it. */
const newerCards = new NewerCards(new URL('water-levels-cards.js', import.meta.url).href, globalThis);

export class CardElement extends HTMLElement {
  #hass;
  #shown = [];
  #timer;
  #size = { width: 0, height: 0 };
  /** Words measured before their lettering has come are drawn, and measured, again. */
  #redrawInOurFonts = () => this.redraw();
  #sizes = new ResizeObserver((entries) => this.#resized(entries.at(-1).contentRect));

  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
  }

  get hass() {
    return this.#hass;
  }

  /** Home Assistant sets this at every change of any state, most of them not ours. */
  set hass(hass) {
    this.#hass = hass;
    newerCards.look(hass);
    const shown = [hass.locale, hass.themes, hass.devices, hass.entities, ...this.statesShown(hass)];
    const same = shown.length === this.#shown.length && shown.every((s, i) => s === this.#shown[i]);
    if (same) return;
    this.#shown = shown;
    this.redraw();
  }

  get size() {
    return this.#size;
  }

  connectedCallback() {
    this.#sizes.observe(this);
    document.fonts.addEventListener('loadingdone', this.#redrawInOurFonts);
    this.#timer = setInterval(() => this.redraw(), REDRAW_EVERY);
    this.redraw();
  }

  disconnectedCallback() {
    this.#sizes.disconnect();
    document.fonts.removeEventListener('loadingdone', this.#redrawInOurFonts);
    clearInterval(this.#timer);
  }

  /** Draw again when a part of this card changes size, for a card that takes no room itself. */
  watchSizeOf(part) {
    this.#sizes.observe(part);
  }

  #resized({ width, height }) {
    const size = { width: Math.round(width), height: Math.round(height) };
    if (size.width === this.#size.width && size.height === this.#size.height) return;
    this.#size = size;
    this.redraw();
  }

  /** Draw the card, once it has all it needs. */
  redraw() {
    if (this.#hass && this.isConnected && this.isReady()) this.draw();
  }
}

/** Ask Home Assistant for the dialog about one entity. */
export function showMoreInfo(element, entityId) {
  const detail = { entityId };
  element.dispatchEvent(new CustomEvent('hass-more-info', { detail, bubbles: true, composed: true }));
}
