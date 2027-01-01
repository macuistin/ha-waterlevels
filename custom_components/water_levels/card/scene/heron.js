/** A heron standing in the shallows. Original artwork for this integration. */

import { markup } from '../markup.js';
import { paths } from './drawing.js';

/** Its height at size 1, from its feet to its crown. */
export const HERON_HEIGHT = 88;

/** The bird of the station's country, where its drawing has one, and our own heron elsewhere. */
export function heron({ x, feet, size, opacity = 1, drawing, veil }) {
  if (drawing?.visitor) {
    return markup`<g class="bird" transform="translate(${x} ${feet}) scale(${size})">${paths(drawing.visitor, veil)}</g>`;
  }
  return markup`<g transform="translate(${x} ${feet}) scale(${size})" opacity="${opacity}">
    <path d="M-3-34V1M4-34V1" stroke="#26343a" stroke-width="2" fill="none"/>
    <path d="M-27-30C-20-46-4-56 12-52C16-42 6-31-8-31C-15-31-21-28-27-30Z" fill="#6f8794"/>
    <path d="M-27-30C-18-40-8-43 4-41C-2-33-16-31-27-30Z" fill="#4f6673"/>
    <path d="M3-50C12-54 13-61 9-68C5-76 8-86 17-87C24-87 26-81 21-79C14-78 14-73 17-67C21-58 18-49 10-45Z" fill="#eef3f3"/>
    <path d="M22-84L42-80L22-79Z" fill="#e8a83a"/>
    <path d="M20-86C12-90 6-86-4-79C5-81 11-82 20-83Z" fill="#22323a"/>
    <circle cx="19.500" cy="-83" r="1.100" fill="#111"/>
  </g>`;
}
