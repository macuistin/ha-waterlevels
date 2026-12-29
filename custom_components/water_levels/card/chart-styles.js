/** The looks of the chart, on the full gauge and on a large tile. */

export const CHART_STYLES = `
  .chart { display: block; max-width: 100%; }
  .chart text:not(.tag) { font: 13px var(--river-body); fill: var(--secondary-text-color); }
  .grid { stroke: var(--divider-color); }
  .typical { stroke: var(--secondary-text-color); stroke-width: 1.5; stroke-dasharray: 2 4; }
  .curve { fill: none; stroke: var(--river); stroke-width: 3; stroke-linejoin: round; }
  .marker { fill: var(--river); stroke: var(--card-background-color); stroke-width: 2; }
`;
