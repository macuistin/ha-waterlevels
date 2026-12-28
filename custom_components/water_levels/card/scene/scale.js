/** Where a level is on a picture: a scale with room for the readings and every level. */

/** `least` is the least the scale spans, so that ripples on a calm river stay ripples. */
export function levelScale(values, { top, bottom, least }) {
  const lowest = Math.min(...values);
  const span = Math.max(Math.max(...values) - lowest, least);
  const low = lowest - span * 0.22;
  const high = lowest + span * 1.1;
  const pixelsPer = (amount) => (amount / (high - low)) * (bottom - top);
  return { low, high, top, bottom, pixelsPer, y: (value) => bottom - pixelsPer(value - low) };
}
