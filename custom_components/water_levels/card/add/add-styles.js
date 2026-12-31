/** The looks of the add screen, inside the full gauge. */

export const ADD_STYLES = `
  .adding { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px 16px; position: relative; }
  .adding form { display: flex; }
  .adding .name, .adding .filter {
    flex: 1; width: auto; min-height: 44px; padding: 0 16px; border: 1px solid var(--divider-color); border-radius: 22px;
    background: var(--card-background-color); color: var(--primary-text-color); font: inherit; cursor: text;
  }
  .bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
  .countries { min-height: 44px; padding: 0 12px; border: 1px solid var(--divider-color); border-radius: 8px; font-size: 14px; }
  .count { font-size: 14px; color: var(--secondary-text-color); }
  .country-list { display: grid; gap: 8px; padding: 10px; border-radius: 12px; background: var(--card-background-color); }
  .boxes { max-height: 240px; overflow: auto; }
  .boxes label { display: flex; align-items: center; gap: 10px; min-height: 44px; }
  .boxes input { flex: none; width: 20px; height: 20px; }
  .warning, .full {
    padding: 10px 14px; border: 2px solid var(--warning-color, #ffa600); border-radius: 12px; font-size: 15px;
    background: color-mix(in srgb, var(--warning-color, #ffa600) 16%, var(--card-background-color));
  }
  /* Under the gauge's header, so it is seen from however far down the list */
  .warning { position: sticky; top: calc(56px + var(--inset-top)); z-index: 1; font-weight: 600; }
  .warning[hidden], .full[hidden] { display: none; }
  .full p { margin: 4px 0; }
  .manage { min-height: 44px; color: var(--river); font-weight: 600; }
  .frame { position: relative; margin: 0 -12px; }
  .adding .map { height: clamp(240px, 45dvh, 460px); z-index: 0; background: var(--card-background-color); }
  :host([dark]) .adding .leaflet-tile { filter: invert(1) hue-rotate(180deg) brightness(0.95) contrast(0.85); }
  .adding .leaflet-control-attribution a { display: inline; padding: 0; color: #0b6e86; }
  .area {
    position: absolute; top: 10px; left: 50%; transform: translateX(-50%); min-height: 44px; padding: 0 16px; white-space: nowrap;
    border: 1px solid var(--divider-color); border-radius: 22px; background: var(--card-background-color); font-weight: 600; box-shadow: 0 2px 8px #0005;
  }
  .pin i { position: absolute; left: 8px; top: 8px; width: 28px; height: 28px; border: 2px solid #fff; border-radius: 50% 50% 50% 0; transform: rotate(-45deg); background: #0b90b0; box-shadow: 0 1px 4px #0006; }
  .pin u { display: grid; place-items: center; height: 100%; transform: rotate(45deg); text-decoration: none; color: #fff; font: 700 14px var(--river-body); }
  .pin.added i { background: #2e7d4a; }
  .pin.chosen i { left: 3px; top: 3px; width: 38px; height: 38px; background: #b97e00; }
  .adding .home-pin { display: grid; place-items: center; font-size: 18px; line-height: 1; border-radius: 50%; background: #fff; color: #111; box-shadow: 0 1px 4px #0006; }
  .status { margin: 4px 2px 0; font-size: 14px; color: var(--secondary-text-color); }
  .status:empty { display: none; }
  .results { display: grid; gap: 8px; }
  .results .found, .sheet { border-radius: 12px; background: var(--card-background-color); }
  .results .found { display: flex; align-items: center; gap: 8px; padding-inline-end: 12px; }
  .found .who { flex: 1; min-width: 0; padding: 10px 14px; text-align: start; }
  .adding b { display: block; font-weight: 600; overflow-wrap: anywhere; }
  .adding small { display: block; font-size: 14px; color: var(--secondary-text-color); }
  .mark { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border-radius: 50%; font-size: 24px; }
  .mark.add { background: #0b6e86; color: #fff; }
  .mark.added { background: color-mix(in srgb, #2e7d4a 25%, transparent); font-size: 20px; }
  .mark:disabled { background: var(--divider-color); color: var(--secondary-text-color); cursor: default; }
  .mark.busy { border: 3px solid var(--divider-color); border-top-color: var(--river); background: none; animation: turn 1s linear infinite; }
  @keyframes turn { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .mark.busy { animation: none; } }
  .sheet { padding: 8px 14px 14px; }
  .sheet .top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .main { width: 100%; min-height: 48px; margin-top: 10px; text-align: center; border-radius: 24px; background: #0b6e86; color: #fff; font-weight: 600; }
  .main:disabled { opacity: 0.55; cursor: default; }
  .toast {
    position: sticky; bottom: 8px; z-index: 1; display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 4px 8px 4px 16px; border-radius: 8px; background: var(--primary-text-color); color: var(--primary-background-color);
  }
  .undo { min-height: 44px; padding: 0 12px; font-weight: 700; }
`;
