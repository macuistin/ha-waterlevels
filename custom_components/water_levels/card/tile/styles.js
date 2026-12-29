/** The looks of the river card in each of its layouts. */

import { CHART_STYLES } from '../chart-styles.js';
import { BASE_STYLES } from '../styles.js';

const PICTURE_STYLES = `
  .picture svg { position: absolute; inset: 0; display: block; }
  .words {
    position: absolute; inset-block-start: 14px; inset-inline-start: 18px; max-width: calc(100% - 96px);
    display: flex; flex-direction: column; gap: 3px; font-size: 16px; line-height: 1.35;
  }
  .name { font-size: 17px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .row, .extra, .when { display: flex; align-items: center; gap: 6px; white-space: nowrap; }
  .row { gap: 12px; }
  .row .chip { align-self: center; }
  .movement { display: flex; align-items: center; gap: 6px; }
  .level { font: 700 calc(46px * var(--level-scale, 1))/1 var(--river-figures); white-space: nowrap; }
  .extra { font-size: 15px; }
  .when { position: absolute; inset-block-end: 12px; inset-inline-start: 18px; font-size: 14px; }
  .small .words { inset-block-start: 12px; inset-inline-start: 14px; max-width: calc(100% - 66px); }
  .small .name { font-size: 14px; }
  .small .extra, .small .row, .small .chip { font-size: calc(14px * var(--now-scale, 1)); }
  .small .level { font-size: calc(36px * var(--level-scale, 1)); }
  .small .when { inset-inline-start: 14px; }
  .strip .words { inset-block: 0; justify-content: center; gap: 0; }
  .strip .level { font-size: 32px; }
  .strip .row > * { flex: none; }
  .narrow .level { font-size: 36px; }
  .narrow .row { gap: 8px; }
  .narrow .extra { font-size: 14px; gap: 4px; }
  .tight .movement { display: none; }
`;

const SMALL_STYLES = `
  .now { display: flex; align-items: center; gap: 4px; white-space: nowrap; }
  .now .icon { width: 14px; height: 14px; }
  .line.tight .now .icon, .square.tight .now .icon { display: none; }
  .bar { position: absolute; inset-block: 0; inset-inline-start: 0; width: 5px; }
  .mini { display: flex; flex-direction: column; justify-content: center; gap: 3px; padding: 0 6px 0 12px; }
  .mini .name { font-size: 12.5px; line-height: 1.2; }
  .mini .level { font-size: calc(21px * var(--level-scale, 1)); }
  .line { display: flex; align-items: center; gap: 10px; padding: 0 14px 0 16px; }
  .line .who { flex: 1; display: grid; gap: 1px; }
  .line .name { font-size: 15px; line-height: 1.25; }
  .line .now { overflow: hidden; color: var(--secondary-text-color); font-size: calc(13px * var(--now-scale, 1)); font-weight: 400; white-space: pre; }
  .line .past { flex: none; width: 86px; }
  .line .spark { display: block; }
  .line .level { flex: none; font-size: 25px; }
  .square .words { inset: 10px 8px 9px 11px; max-width: none; gap: 2px; }
  .square .name { font-size: 13px; line-height: 1.25; }
  .square .level { font-size: calc(28px * var(--level-scale, 1)); }
  .square .now { margin-block-start: auto; overflow: hidden; font-size: calc(12.5px * var(--now-scale, 1)); }
  .edge { position: absolute; inset: 0; border: 3px solid; border-radius: inherit; }
`;

const LARGE_STYLES = `
  .tall .words { max-width: calc(100% - 28px); inset-inline-start: 14px; font-size: 15px; }
  .tall .row { flex-wrap: wrap; gap: 4px 10px; }
  .large, .wall { display: flex; flex-direction: column; }
  .scene { position: relative; flex: none; height: 46%; overflow: hidden; }
  .panel { flex: 1; min-height: 0; display: flex; flex-direction: column; background: var(--card-background-color); color: var(--primary-text-color); }
  .facts { flex: none; display: flex; flex-wrap: wrap; gap: 2px 18px; padding: 10px 16px 0; font-size: 15px; }
  .history { flex: 1; min-height: 0; margin: 10px 10px 6px; overflow: hidden; }
  .wall .words { inset-inline-start: 20px; max-width: var(--words-room); gap: 6px; font-size: 18px; }
  .wall .name { font-size: 21px; }
  .wall .level { font-size: calc(92px * var(--level-scale, 1)); }
  .wall .facts { font-size: 17px; }
  .wall .scene { height: 56%; }
  @container (min-width: 760px) {
    .wall { flex-direction: row; }
    .wall .scene { width: 54%; height: 100%; }
    .wall .facts { flex-direction: column; padding-block-start: 18px; }
  }
  ${CHART_STYLES}
`;

export const TILE_STYLES = `
  ${BASE_STYLES}
  :host { height: 100%; --river: #0b6e86; }
  :host([dark]) { --river: #5fc3dc; }
  ha-card {
    height: var(--tile-height, 200px); transition: none; overflow: hidden; border: 0; position: relative;
    background: #0f5c76; color: #fff; container-type: inline-size;
  }
  :host([plain]) ha-card { background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color); }
  :host([fills]) ha-card { height: 100%; }
  .river { position: absolute; inset: 0; width: 100%; height: 100%; font-weight: 600; border-radius: inherit; }
  .message { color: #fff; }
  ${PICTURE_STYLES}
  ${SMALL_STYLES}
  ${LARGE_STYLES}
`;
