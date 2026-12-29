/** The cards' settings, as Home Assistant's own form shows them. */

import { word } from './words.js';

const INTEGRATION = 'water_levels';

/** A country is a device too, but it has no sensor, so only stations are offered. */
const STATIONS = { entity: [{ integration: INTEGRATION, domain: 'sensor' }] };

export const RIVER = [
  { name: 'device', required: true, selector: { device: STATIONS } },
  { name: 'name', selector: { text: {} } },
];

const LIST = [
  { name: 'title', selector: { text: {} } },
  { name: 'devices', selector: { device: { ...STATIONS, multiple: true } } },
];

const LABELS = { device: 'station', name: 'own_name', title: 'title', devices: 'stations' };

/** What the form calls a setting, in the user's language. */
export const labelOf = (hass, { name }) => word(hass, LABELS[name]);

/** The form asks for its labels without `hass`, so they are in the page's language. */
function form(schema) {
  const page = { locale: { language: document.documentElement.lang || 'en' } };
  return { schema, computeLabel: (field) => labelOf(page, field) };
}

/** One station and a name for it: the badge has no other settings. */
export const badgeForm = () => form(RIVER);
export const listForm = () => form(LIST);
