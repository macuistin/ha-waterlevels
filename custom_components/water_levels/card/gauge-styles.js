/** The full gauge's looks: Home Assistant's own colours around the picture of the river. */

import { ADD_STYLES } from './add/add-styles.js';
import { CHART_STYLES } from './chart-styles.js';
import { WAVE_LENGTH } from './scene/gauge-scene.js';
import { LINE_STYLES } from './station-lines.js';
import { BASE_STYLES } from './styles.js';

export const GAUGE_STYLES = `
  ${BASE_STYLES}
  [hidden] { display: none !important; }
  :host {
    display: contents; --river: #0b6e86;
    /* Home Assistant's own variable first: its Android app says there how tall the status bar is */
    --inset-top: var(--safe-area-inset-top, env(safe-area-inset-top, 0px));
    --inset-bottom: var(--safe-area-inset-bottom, env(safe-area-inset-bottom, 0px));
    --tallest: min(94dvh, 100dvh - 2 * max(var(--inset-top), var(--inset-bottom)));
  }
  :host([dark]) { --river: #5fc3dc; }
  dialog {
    width: min(96vw, 1000px); max-width: none; max-height: var(--tallest); padding: 0; border: 0;
    border-radius: 16px; overflow: auto; overscroll-behavior: contain; container-type: inline-size;
    background: var(--primary-background-color); color: var(--primary-text-color);
    font: 16px/1.4 var(--river-body); box-shadow: 0 12px 48px #0008;
  }
  dialog::backdrop { background: #0009; }
  header {
    position: sticky; top: 0; z-index: 1; display: flex; align-items: center; padding: 6px 8px;
    background: var(--card-background-color);
  }
  h2 { flex: 1; margin: 0 6px; font-size: 20px; font-weight: 600; overflow-wrap: anywhere; }
  .round { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border-radius: 50%; }
  .round:hover { background: var(--divider-color); }
  .round .icon { width: 22px; height: 22px; }
  .stations { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 12px; border-radius: 22px; font-size: 15px; font-weight: 600; }
  .stations:hover, .stations[aria-pressed=true] { background: var(--divider-color); }
  .stations[aria-pressed=true] span { display: none; }
  .stations .icon { width: 22px; height: 22px; }
  .lines { display: grid; align-content: start; gap: 10px; padding: 12px; }
  ${LINE_STYLES}
  ${ADD_STYLES}
  .add-station { display: block; width: calc(100% - 24px); min-height: 48px; margin: 0 12px 16px; position: sticky; bottom: 8px; text-align: center; border-radius: 24px; background: #0b6e86; color: #fff; font-weight: 600; }
  .lines .line { min-height: 76px; padding: 8px 14px 8px 20px; border-radius: 12px; background: var(--card-background-color); }
  .lines .line::before { inset-block: 14px; inset-inline-start: 8px; }
  .lines .line:hover { background: color-mix(in srgb, var(--river) 8%, var(--card-background-color)); }
  .lines [aria-current] { box-shadow: inset 0 0 0 2px var(--river); }
  .about { padding: 4px 20px 16px; background: var(--card-background-color); font-size: 15px; }
  .about p { margin: 0 0 6px; }
  a { color: var(--river); display: inline-block; padding: 8px 0; }
  .hero { position: relative; height: 390px; overflow: hidden; color: #fff; }
  .hero svg:not(.icon) { position: absolute; inset: 0; display: block; }
  .waves { animation: waves 6s linear 5; animation-delay: var(--waves-began, 0s); }
  @keyframes waves { to { transform: translateX(${WAVE_LENGTH}px); } }
  @media (prefers-reduced-motion: reduce) { .waves { animation: none; } }
  .words { position: absolute; inset-block-start: 16px; inset-inline-start: 20px; display: grid; gap: 6px; justify-items: start; max-width: var(--words-room); }
  .level { font: 700 calc(64px * var(--level-scale, 1))/1 var(--river-figures); white-space: nowrap; }
  .moment { display: flex; align-items: center; gap: 6px; font-size: 17px; font-weight: 600; }
  .plain { background: #062b38cc; padding: 4px 12px; }
  .badges {
    position: absolute; inset-block-end: 16px; inset-inline-start: 16px; display: grid; gap: 6px;
    padding: 10px 14px; border-radius: 8px; background: #062b38b8; font-size: 15px; font-weight: 600;
  }
  .badge { display: flex; align-items: center; gap: 8px; white-space: nowrap; }
  .replay { display: flex; align-items: center; gap: 8px; padding: 6px 14px 6px 6px; font-size: 14px; color: var(--secondary-text-color); }
  .replay span { white-space: nowrap; }
  .replay .round { color: var(--river); }
  input[type=range] { flex: 1; width: 0; height: 44px; margin: 0; accent-color: var(--river); cursor: pointer; }
  .facts { display: grid; gap: 12px; align-content: start; padding: 12px; }
  .panel { padding: 12px; border-radius: 12px; background: var(--card-background-color); }
  .panel:empty { display: none; }
  h3 { margin: 0 0 8px; font-size: 15px; font-weight: 600; }
  .periods { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
  .periods button, .levels button {
    min-height: 44px; padding: 0 14px; border: 1px solid var(--divider-color); border-radius: 8px; font-size: 15px;
  }
  .periods [aria-pressed=true] { background: color-mix(in srgb, var(--river) 22%, transparent); font-weight: 600; }
  .history { min-height: 230px; }
  .history .message { padding: 24px 4px; color: var(--secondary-text-color); }
  ${CHART_STYLES}
  .fact { display: grid; grid-template-columns: 28px 1fr 18px; align-items: center; gap: 4px; width: 100%; min-height: 52px; }
  .fact > .icon:first-child { color: var(--river); }
  .fact > .icon:last-child, .fact small { color: var(--secondary-text-color); }
  .fact b { display: block; font-weight: 600; }
  .fact small { display: block; font-size: 14px; }
  .official { border-inline-start: 4px solid var(--warning-color, #ffa600); }
  .official h3, .unchecked { display: flex; align-items: center; gap: 8px; }
  .official .icon { flex: none; width: 20px; height: 20px; }
  .official p { margin: 0 0 8px; white-space: pre-line; overflow-wrap: anywhere; }
  .official summary { min-height: 44px; padding: 6px 0; cursor: pointer; }
  .official summary small, .official .headline small { display: block; font-size: 14px; color: var(--secondary-text-color); }
  .levels { display: flex; flex-wrap: wrap; gap: 8px; }
  .levels button { display: flex; align-items: center; gap: 8px; }
  .levels i { width: 12px; height: 12px; border-radius: 3px; flex: none; }
  @container (max-width: 500px) {
    .stations span { display: none; }
    .stations { padding: 0 11px; }
  }
  @container (min-width: 700px) {
    .lines { grid-template-columns: 1fr 1fr; min-height: calc(min(var(--tallest), 800px) - 56px); }
    .lines .line { grid-template-columns: minmax(0, 1fr) 140px auto; }
    .body { display: grid; grid-template-columns: 46fr 54fr; }
    .river {
      position: sticky; top: 56px; align-self: start; display: flex; flex-direction: column;
      height: calc(min(var(--tallest), 800px) - 56px);
    }
    .hero { flex: 1; height: auto; }
  }
  @media (max-width: 600px) {
    dialog { width: 100vw; height: 100dvh; max-height: none; padding-bottom: var(--inset-bottom); border-radius: 0; margin: 0; }
    header { padding-top: calc(6px + var(--inset-top)); }
  }
`;
