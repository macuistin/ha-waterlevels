/** Small line icons, drawn in the colour of the words beside them. */

import { markup } from './markup.js';

function icon(paths) {
  return markup`<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}

export const ICONS = {
  clock: icon(markup`<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5l3.500 2"/>`),
  temperature: icon(
    markup`<path d="M10 13.500V5a2 2 0 0 1 4 0v8.500a4.500 4.500 0 1 1-4 0Z"/><path d="M12 17.500v-5"/>`,
  ),
  flow: icon(markup`<path d="M3 7q3-3 6 0t6 0 6 0M3 12q3-3 6 0t6 0 6 0M3 17q3-3 6 0t6 0 6 0"/>`),
  rising: icon(markup`<path d="M12 20V4M5 11l7-7 7 7"/>`),
  falling: icon(markup`<path d="M12 4v16M5 13l7 7 7-7"/>`),
  steady: icon(markup`<path d="M4 12h16M13 5l7 7-7 7"/>`),
};
