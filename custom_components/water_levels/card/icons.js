/** Small line icons, drawn in the colour of the words beside them. */

import { markup } from './markup.js';

function icon(paths) {
  return markup`<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}

export const ICONS = {
  settings: icon(
    markup`<circle cx="12" cy="12" r="3"/><path d="M19.400 15a1.650 1.650 0 0 0 .330 1.820l.060.060a2 2 0 1 1-2.830 2.830l-.060-.060a1.650 1.650 0 0 0-1.820-.330 1.650 1.650 0 0 0-1 1.510V21a2 2 0 0 1-4 0v-.090A1.650 1.650 0 0 0 9 19.400a1.650 1.650 0 0 0-1.820.330l-.060.060a2 2 0 1 1-2.830-2.830l.060-.060a1.650 1.650 0 0 0 .330-1.820 1.650 1.650 0 0 0-1.510-1H3a2 2 0 0 1 0-4h.090A1.650 1.650 0 0 0 4.600 9a1.650 1.650 0 0 0-.330-1.820l-.060-.060a2 2 0 1 1 2.830-2.830l.060.060a1.650 1.650 0 0 0 1.820.330H9a1.650 1.650 0 0 0 1-1.510V3a2 2 0 0 1 4 0v.090a1.650 1.650 0 0 0 1 1.510 1.650 1.650 0 0 0 1.820-.330l.060-.060a2 2 0 1 1 2.830 2.830l-.060.060a1.650 1.650 0 0 0-.330 1.820V9a1.650 1.650 0 0 0 1.510 1H21a2 2 0 0 1 0 4h-.090a1.650 1.650 0 0 0-1.510 1z"/>`,
  ),
  back: icon(markup`<path d="M20 12H4M11 5l-7 7 7 7"/>`),
  close: icon(markup`<path d="M6 6l12 12M18 6L6 18"/>`),
  list: icon(markup`<path d="M9 6h11M9 12h11M9 18h11M4.500 6v.1M4.500 12v.1M4.500 18v.1"/>`),
  about: icon(markup`<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.500v.1"/>`),
  play: icon(markup`<path d="M8 5l11 7-11 7Z" fill="currentColor"/>`),
  stop: icon(markup`<path d="M8 5v14M16 5v14" stroke-width="3"/>`),
  more: icon(markup`<path d="M9 5l7 7-7 7"/>`),
  measure: icon(markup`<path d="M4 18l5-6 4 3 7-9"/>`),
  typical: icon(markup`<path d="M3 9q3-3 6 0t6 0 6 0M3 16h2M9 16h2M15 16h2M20 16h1"/>`),
  warning: icon(markup`<path d="M12 4L2.500 20h19Z"/><path d="M12 10v4.500M12 17.200v.1"/>`),
  clock: icon(markup`<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5l3.500 2"/>`),
  temperature: icon(
    markup`<path d="M10 13.500V5a2 2 0 0 1 4 0v8.500a4.500 4.500 0 1 1-4 0Z"/><path d="M12 17.500v-5"/>`,
  ),
  flow: icon(markup`<path d="M3 7q3-3 6 0t6 0 6 0M3 12q3-3 6 0t6 0 6 0M3 17q3-3 6 0t6 0 6 0"/>`),
  rising: icon(markup`<path d="M12 20V4M5 11l7-7 7 7"/>`),
  falling: icon(markup`<path d="M12 4v16M5 13l7 7 7-7"/>`),
  steady: icon(markup`<path d="M4 12h16M13 5l7 7-7 7"/>`),
};
