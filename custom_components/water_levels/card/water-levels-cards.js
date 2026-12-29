/**
 * The dashboard cards of the Water Levels integration.
 *
 * Unofficial: not made or endorsed by any of the bodies that publish the readings.
 */

import { BADGE, RiverBadge } from './badge.js';
import { loadFonts } from './fonts.js';
import { GAUGE, Gauge } from './gauge.js';
import { LIST_CARD, ListCard } from './list-card.js';
import { RIVER_CARD, RiverCard, riverCardFor } from './river-card.js';
import { RIVER_EDITOR, RiverEditor } from './river-editor.js';

const DOCUMENTATION =
  'https://github.com/macuistin/ha-waterlevels/blob/main/docs/dashboard-cards.md';

const CARDS = [
  {
    type: RIVER_CARD,
    element: RiverCard,
    name: 'Water Levels: river',
    description: 'One river station, from a small tile to a whole wall. You choose the size.',
    getEntitySuggestion: riverCardFor,
  },
  {
    type: LIST_CARD,
    element: ListCard,
    name: 'Water Levels: list of rivers',
    description: 'Your river stations, a line each, with the last 24 hours of every one.',
  },
];

const BADGES = [
  {
    type: BADGE,
    element: RiverBadge,
    name: 'Water Levels: river',
    description: 'The level of one river station. A tap opens its full gauge.',
  },
];

/** A dashboard may list this file twice, by hand and by the integration. */
function define(name, element) {
  if (customElements.get(name)) return false;
  customElements.define(name, element);
  return true;
}

/** Offer our elements where Home Assistant looks for those of others. */
function offer(ours, offered) {
  for (const { element, ...described } of ours) {
    if (define(described.type, element)) {
      offered.push({ ...described, preview: true, documentationURL: DOCUMENTATION });
    }
  }
}

define(GAUGE, Gauge);
define(RIVER_EDITOR, RiverEditor);
offer(CARDS, (window.customCards ??= []));
offer(BADGES, (window.customBadges ??= []));
loadFonts();
