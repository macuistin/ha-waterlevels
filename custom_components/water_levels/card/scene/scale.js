/** Where a level is on a picture: a scale with room for the readings and every level. */

const STEPS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];

/** The smallest round step whose marks are at least `spacing` pixels apart. */
export function stepFor(scale, spacing) {
  return STEPS.find((step) => scale.pixelsPer(step) >= spacing) ?? STEPS.at(-1);
}

/** `least` is the least the scale spans, so that ripples on a calm river stay ripples. */
export function levelScale(values, { top, bottom, least }) {
  const lowest = Math.min(...values);
  const span = Math.max(Math.max(...values) - lowest, least);
  const low = lowest - span * 0.22;
  const high = lowest + span * 1.1;
  const pixelsPer = (amount) => (amount / (high - low)) * (bottom - top);
  return { low, high, top, bottom, pixelsPer, y: (value) => bottom - pixelsPer(value - low) };
}

/** Heights moved apart to be `gap` from each other, in the order given (highest first). */
export function spreadOut(heights, gap, { top, bottom }) {
  const placed = [];
  for (const y of heights) placed.push(Math.max(y, (placed.at(-1) ?? top - gap) + gap));
  let limit = bottom;
  for (let i = placed.length - 1; i >= 0; i -= 1) {
    placed[i] = Math.min(placed[i], limit);
    limit = placed[i] - gap;
  }
  return placed;
}
