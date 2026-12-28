/**
 * The dashboard cards of the Water Levels integration.
 *
 * Unofficial: not made or endorsed by any of the bodies that publish the readings.
 */

import { loadFonts } from './fonts.js';
import { GAUGE, Gauge } from './gauge.js';
import { LIST_CARD, ListCard } from './list-card.js';
import { RIVER_CARD, RiverCard, riverCardFor } from './river-card.js';

const DOCUMENTATION =
  'https://github.com/macuistin/ha-waterlevels/blob/main/docs/dashboard-cards.md';

const CARDS = [
  {
    type: RIVER_CARD,
    element: RiverCard,
    name: 'Water Levels: river',
    description: 'One river station as a picture, with its staff gauge and flood levels.',
    getEntitySuggestion: riverCardFor,
  },
  {
    type: LIST_CARD,
    element: ListCard,
    name: 'Water Levels: list of rivers',
    description: 'Your river stations, a line each, with the last 24 hours of every one.',
  },
];

if (!customElements.get(GAUGE)) customElements.define(GAUGE, Gauge);
window.customCards ??= [];
for (const { element, ...card } of CARDS) {
  // A dashboard may list the file twice, by hand and by the integration
  if (!customElements.get(card.type)) {
    customElements.define(card.type, element);
    window.customCards.push({ ...card, preview: true, documentationURL: DOCUMENTATION });
  }
}
loadFonts();
