/** The colour of each stage, and of the words on it. */

const DARK_INK = '#14222a';

export const STAGE_COLOURS = {
  low: { fill: '#8fb2ff', ink: DARK_INK },
  watch: { fill: '#f2b01e', ink: DARK_INK },
  alert: { fill: '#f07a2b', ink: DARK_INK },
  serious: { fill: '#c9282d', ink: '#ffffff' },
};

/** The colour that marks a station: its stage, grey for an old reading, or else `calm`. */
export function stageColour({ water, stage }, calm) {
  if (water.stale) return 'var(--disabled-text-color, #7f8c91)';
  return STAGE_COLOURS[stage]?.fill ?? calm;
}
