/** The styles that every card shares. */

export const BASE_STYLES = `
  :host {
    display: block;
    --river-body: 'Water Levels Barlow', var(--ha-font-family-body, Roboto, sans-serif);
    --river-figures: 'Water Levels Barlow Condensed', 'Arial Narrow', sans-serif;
    font-family: var(--river-body);
    -webkit-font-smoothing: antialiased;
  }
  * { box-sizing: border-box; min-width: 0; }
  button {
    font: inherit; color: inherit; background: none; border: 0; margin: 0; padding: 0;
    text-align: start; cursor: pointer; -webkit-tap-highlight-color: transparent;
  }
  button:focus-visible { outline: 3px solid var(--primary-color); outline-offset: -3px; }
  .icon { width: 18px; height: 18px; flex: none; }
  .chip {
    border-radius: 99px; padding: 1px 10px; font-size: 14px; font-weight: 600;
    white-space: nowrap; align-self: flex-start;
  }
  .warned { margin-inline-end: 4px; }
  .warned .icon { width: 1em; height: 1em; vertical-align: -0.12em; }
  .message { display: block; padding: 16px; color: var(--primary-text-color); }
`;
