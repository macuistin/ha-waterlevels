/** What the numbers of a river come to, in words: how far it is from its levels. */

import { numberText, withUnit } from './data/number-text.js';
import { word } from './words.js';

function amount(hass, { water }, value) {
  return withUnit(numberText(hass, Math.abs(value), water.decimals), water.unit);
}

/** How far it is to the next level up, or past the highest one reached, and that level's entity. */
export function nextLevel(hass, station) {
  const flood = station.levels.filter((level) => level.name !== 'low');
  const { value } = station.water;
  const next = flood.findLast((level) => level.value > value);
  const level = next ?? flood[0];
  if (!level) return undefined;
  const words = { amount: amount(hass, station, level.value - value), level: word(hass, level.name) };
  return { text: word(hass, next ? 'below_level' : 'above_level', words), entityId: level.entityId };
}

/** How far it is from the level it usually has, or undefined where that is not known. */
export function besideTypical(hass, station) {
  const { typical, water } = station;
  if (typical === undefined) return undefined;
  const apart = Number((water.value - typical).toFixed(water.decimals));
  const [key] = [apart > 0 && 'above_typical', apart < 0 && 'below_typical', 'at_typical'].filter(Boolean);
  return { text: word(hass, key, { amount: amount(hass, station, apart) }) };
}

/** How far it has come since a day ago, with its sign. */
export function dayChange(hass, station, dayAgo) {
  const change = Number((station.water.value - dayAgo).toFixed(station.water.decimals));
  const sign = change > 0 ? '+' : '−';
  return word(hass, 'in_a_day', { amount: `${change === 0 ? '' : sign}${amount(hass, station, change)}` });
}
