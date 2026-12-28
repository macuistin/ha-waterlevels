/** The river card's settings, as Home Assistant's own form shows them. */

import { word } from './words.js';

const INTEGRATION = 'water_levels';

const SCHEMA = [
  {
    name: 'device',
    required: true,
    // A country is a device too, but it has no sensor, so only stations are offered
    selector: { device: { entity: [{ integration: INTEGRATION, domain: 'sensor' }] } },
  },
  { name: 'name', selector: { text: {} } },
];

const LABELS = { device: 'station', name: 'own_name' };

/** The form asks for its labels without `hass`, so they are in the page's language. */
export function cardForm() {
  const page = { locale: { language: document.documentElement.lang || 'en' } };
  return { schema: SCHEMA, computeLabel: ({ name }) => word(page, LABELS[name]) };
}
