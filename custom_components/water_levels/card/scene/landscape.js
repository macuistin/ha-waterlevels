/** The sky and the hills behind the river. */

import { markup } from '../markup.js';
import { horizonShapes, inLight } from './drawing.js';

const STARS = 26;
/** Shares of the picture from one star to the next. They never fall into lines, at any size. */
const STAR_STEP = { x: 0.7549, y: 0.5698 };
/** The sun's height, in degrees, at which it is drawn at its highest. */
const HIGH_SUN = 30;

function stars({ width, height }, clearness) {
  if (!clearness) return '';
  return Array.from({ length: STARS }, (_, i) => {
    const x = ((i * STAR_STEP.x) % 1) * width;
    const y = ((i * STAR_STEP.y) % 1) * height * 0.5;
    const opacity = clearness * (0.4 + (i % 4) * 0.15);
    return markup`<circle cx="${x}" cy="${y}" r="${i % 3 ? 0.8 : 1.3}" fill="#fff" opacity="${opacity}"/>`;
  });
}

function sunOrMoon({ height }, light, { x, radius }) {
  const risen = light.isMoon ? 1 : Math.min(Math.max(light.altitude / HIGH_SUN, 0), 1);
  const y = height * (0.48 - 0.28 * risen);
  return markup`<circle cx="${x}" cy="${y}" r="${radius}" fill="${light.colours.disc}"/>`;
}

/** The far hill, what a country's drawing puts on it, and the near hill in front. */
function hills(size, light, horizon, drawing) {
  const { width: w, height: h } = size;
  const near = horizon + 24;
  const relief = drawing?.land.relief ?? 1;
  const colourOf = (own, theirs) => (drawing ? inLight(theirs, light.veil) : own);
  const far = colourOf(light.colours.farHill, drawing?.land.far);
  const front = colourOf(light.colours.nearHill, drawing?.land.near);
  const up = (from, by) => from - by * relief;
  return markup`<path fill="${far}" d="M0 ${horizon}C${w * 0.2} ${up(horizon, 34)} ${w * 0.35}
      ${up(horizon, -14)} ${w * 0.55} ${up(horizon, 8)}S${w * 0.85} ${up(horizon, 34)} ${w} ${up(horizon, 10)}V${h}H0Z"/>
    ${drawing ? horizonShapes(size, drawing, { feet: up(horizon, 8), veil: light.veil }) : ''}
    <path fill="${front}" d="M0 ${near}C${w * 0.25} ${up(near, 30)} ${w * 0.4}
      ${up(near, -10)} ${w * 0.65} ${up(near, 10)}S${w * 0.9} ${up(near, 24)} ${w} ${up(near, 6)}V${h}H0Z"/>`;
}

export function skyGradient(id, colours) {
  return markup`<linearGradient id="${id}" x2="0" y2="1"><stop stop-color="${colours.skyTop}"/>
    <stop offset=".45" stop-color="${colours.skyMiddle}"/>
    <stop offset=".72" stop-color="${colours.skyLow}"/></linearGradient>`;
}

/** Darkens the side where the words are, so they can be read on any sky. */
export function shadeGradient(id, opacity) {
  return markup`<linearGradient id="${id}"><stop stop-color="#062b38" stop-opacity="${opacity}"/>
    <stop offset=".62" stop-color="#062b38" stop-opacity="0"/></linearGradient>`;
}

/** `disc` is where the sun or moon stands, or undefined where words need the room. */
export function landscape(size, light, { skyId, horizon, disc, drawing }) {
  return markup`<rect width="${size.width}" height="${size.height}" fill="url(#${skyId})"/>
    ${stars(size, light.stars)}
    ${disc ? sunOrMoon(size, light, disc) : ''}
    ${hills(size, light, horizon, drawing)}`;
}
