/** The full gauge of one station, which opens over the dashboard when a card is tapped. */

import { BackButton } from './back-button.js';
import { CardElement, showMoreInfo } from './card-element.js';
import { evenlySpaced, readHistory, readHourlyMeans, recentSeries, valueAt } from './data/history.js';
import { agoText, dateText, numberText, spanText, timeText } from './data/number-text.js';
import { readStation, stageOf, stationStates } from './data/station.js';
import { GAUGE_STYLES } from './gauge-styles.js';
import { about, facts, wordsNow, wordsThen, yourLevels } from './gauge-words.js';
import { ICONS } from './icons.js';
import { fill, markup, trusted } from './markup.js';
import { Replay } from './replay.js';
import { lightAt } from './scene/daylight.js';
import { gaugeScene } from './scene/gauge-scene.js';
import { levelChart } from './scene/level-chart.js';
import { valueText } from './station-words.js';
import { word } from './words.js';

export const GAUGE = 'water-levels-gauge';

const HOUR = 3_600_000;
const DAY_HOURS = 24;
const CHART_HEIGHT = 230;
/** Home Assistant keeps states for ten days as a rule, and hourly means for good. */
const PERIODS = [
  { hours: DAY_HOURS, count: 24, unit: 'hour', readings: 97 },
  { hours: 7 * DAY_HOURS, count: 7, unit: 'day', readings: 337 },
  { hours: 30 * DAY_HOURS, count: 30, unit: 'day', isHourlyMeans: true },
];

export class Gauge extends CardElement {
  #device;
  #name;
  #station;
  #period = PERIODS[0];
  /** The recorded points of each period that has been asked for. */
  #points = new Map();
  #replay = new Replay(() => this.#drawMoment());
  #backButton = new BackButton(() => this.#dialog.close());
  #openedAt = performance.now();
  #opensNext;

  /** Which station, and the name a card gave it. */
  show(device, name) {
    this.#device = device;
    this.#name = name;
    this.redraw();
    this.#dialog.showModal();
    this.#backButton.opened();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this.#replay.stop();
  }

  statesShown(hass) {
    return this.#device ? stationStates(hass, this.#device) : [];
  }

  isReady() {
    return Boolean(this.#device);
  }

  draw() {
    this.#prepare();
    const station = readStation(this.hass, this.#device);
    if (!station) {
      this.#dialog.close();
      return;
    }
    this.#station = { ...station, name: this.#name || station.name };
    this.toggleAttribute('dark', this.hass.themes?.darkMode === true);
    fill(this.#part('h2'), markup`${this.#station.name}`);
    fill(this.#part('.about'), about(this.hass, this.#station));
    fill(this.#part('.rows'), facts(this.hass, this.#station));
    fill(this.#part('.numbers'), yourLevels(this.hass, this.#station));
    fill(this.#part('.start'), markup`${agoText(this.hass, Date.now() - DAY_HOURS * HOUR)}`);
    this.#drawPeriods();
    this.#drawMoment();
    this.#load(PERIODS[0]);
    this.#load(this.#period);
  }

  get #dialog() {
    return this.#part('dialog');
  }

  #part(selector) {
    return this.shadowRoot.querySelector(selector);
  }

  /** What stays while the readings in it change, so that nothing loses the focus. */
  #prepare() {
    if (this.#dialog) return;
    const say = (key) => word(this.hass, key);
    this.shadowRoot.innerHTML = markup`<style>${trusted(GAUGE_STYLES)}</style>
      <dialog aria-labelledby="name">
        <header>
          <button class="round close" type="button" aria-label="${say('close')}">${ICONS.close}</button>
          <h2 id="name"></h2>
          <button class="round source" type="button" aria-expanded="false" aria-label="${say('about')}">${ICONS.about}</button>
        </header>
        <div class="about" hidden></div>
        <div class="body">
          <section class="river">
            <div class="hero"></div>
            <div class="replay">
              <button class="round play" type="button"></button>
              <span class="start"></span>
              <input type="range" min="0" max="1" step="any" value="1" aria-label="${say('replay')}">
              <span>${say('now')}</span>
            </div>
          </section>
          <section class="facts">
            <div class="panel"><div class="periods"></div><div class="history"></div></div>
            <div class="panel rows"></div>
            <div class="panel numbers"></div>
          </section>
        </div>
      </dialog>`;
    this.#listen();
    this.watchSizeOf(this.#dialog);
  }

  #listen() {
    const dialog = this.#dialog;
    dialog.addEventListener('close', () => this.#leave());
    // Home Assistant has shortcuts on single letters, which would open things behind this
    dialog.addEventListener('keydown', (event) => event.stopPropagation());
    dialog.addEventListener('click', (event) => this.#clicked(event));
    this.#part('input').addEventListener('input', (event) => this.#slide(event.target));
  }

  #clicked({ target }) {
    const button = target.closest('button');
    if (target === this.#dialog || button?.matches('.close')) this.#dialog.close();
    else if (button?.matches('.source')) this.#toggleAbout(button);
    else if (button?.matches('.play')) this.#playOrStop();
    else if (button?.dataset.period) this.#choosePeriod(PERIODS[button.dataset.period]);
    else if (button?.dataset.entity) this.#openEntity(button.dataset.entity);
  }

  async #leave() {
    const card = this.getRootNode().host;
    this.#replay.stop();
    await this.#backButton.closed();
    this.remove();
    if (this.#opensNext) showMoreInfo(card, this.#opensNext);
  }

  /** Home Assistant's own dialog can't show over this one, so this one makes way for it. */
  #openEntity(entityId) {
    this.#opensNext = entityId;
    this.#dialog.close();
  }

  #toggleAbout(button) {
    const section = this.#part('.about');
    section.hidden = !section.hidden;
    button.setAttribute('aria-expanded', String(!section.hidden));
  }

  #playOrStop() {
    if (this.#replay.isPlaying) {
      this.#replay.stop();
      this.#drawMoment();
      return;
    }
    this.#choosePeriod(PERIODS[0]);
    this.#replay.play();
  }

  #slide(slider) {
    if (this.#period !== PERIODS[0]) this.#choosePeriod(PERIODS[0]);
    this.#replay.moveTo(slider.valueAsNumber);
  }

  #choosePeriod(period) {
    this.#period = period;
    this.#drawPeriods();
    this.#drawChart();
    this.#load(period);
  }

  async #load(period) {
    const { entityId } = this.#station.water;
    const points = await this.#ask(period, entityId).catch(() => []);
    if (points === this.#points.get(period)) return;
    this.#points.set(period, points);
    this.#drawMoment();
  }

  async #ask({ hours, isHourlyMeans }, entityId) {
    if (isHourlyMeans) return readHourlyMeans(this.hass, entityId, hours);
    return (await readHistory(this.hass, [entityId], hours))[entityId];
  }

  /** The last day in steps that the slider and the chart share. */
  get #lastDay() {
    const { hours, readings } = PERIODS[0];
    const current = this.#station.water.value ?? 0;
    return recentSeries(this.#points.get(PERIODS[0]), current, { hours, count: readings });
  }

  /** The river at the moment the slider is at. */
  get #moment() {
    const series = this.#lastDay;
    const { position } = this.#replay;
    const time = series[0].time + position * (series.at(-1).time - series[0].time);
    const value = valueAt(series, position);
    return { series, time, value, stage: stageOf(this.#station.levels, value) };
  }

  #drawMoment() {
    if (!this.#station) return;
    const moment = this.#moment;
    this.#drawHero(moment);
    this.#drawReplay(moment);
    this.#drawChart(moment);
  }

  #drawHero(moment) {
    const { hass } = this;
    const station = this.#station;
    const hero = this.#part('.hero');
    const { offsetWidth: width, offsetHeight: height } = hero;
    if (!width) return;
    const unread = station.water.stale || station.water.value === undefined;
    // The picture is new at every step of a replay, and its waves go on where they were
    this.style.setProperty('--waves-began', `${this.#openedAt - performance.now()}ms`);
    const picture = gaugeScene({
      size: { width, height },
      station,
      value: moment.value,
      stage: moment.stage,
      values: moment.series.map((reading) => reading.value),
      light: lightAt(station, moment.time, { faded: unread }),
      numberText: (value, decimals) => numberText(hass, value, decimals),
      nameOf: (name) => word(hass, name),
    });
    const words = this.#replay.isNow ? wordsNow(hass, station) : wordsThen(hass, station, moment);
    fill(hero, markup`${picture}${words}`);
  }

  #drawReplay({ value, time }) {
    const { hass } = this;
    const { isPlaying, isNow, position } = this.#replay;
    const slider = this.#part('input');
    slider.value = position;
    const when = isNow ? word(hass, 'now') : timeText(hass, time);
    slider.setAttribute('aria-valuetext', `${when}, ${valueText(hass, { ...this.#station.water, value })}`);
    const button = this.#part('.play');
    fill(button, isPlaying ? ICONS.stop : ICONS.play);
    button.setAttribute('aria-label', word(hass, isPlaying ? 'stop' : 'play'));
  }

  #drawPeriods() {
    const buttons = PERIODS.map(
      (period, i) => markup`<button type="button" data-period="${i}">${spanText(this.hass, period.count, period.unit)}</button>`,
    );
    fill(this.#part('.periods'), buttons);
    this.shadowRoot.querySelectorAll('[data-period]').forEach((button, i) => {
      button.setAttribute('aria-pressed', String(PERIODS[i] === this.#period));
    });
  }

  #drawChart(moment = this.#moment) {
    const chart = this.#part('.history');
    const width = chart.clientWidth;
    const period = this.#period;
    const recorded = this.#points.get(period);
    // Until the recorder answers, what was there stays
    if (!width || !recorded) return;
    const now = moment.series.at(-1).time;
    const points = this.#chartPoints(period, recorded, now);
    if (points.length < 2) {
      fill(chart, markup`<span class="message">${word(this.hass, 'no_history')}</span>`);
      return;
    }
    const isDay = period === PERIODS[0];
    const drawing = levelChart({
      size: { width, height: CHART_HEIGHT },
      station: this.#station,
      points,
      span: { from: now - period.hours * HOUR, to: now },
      marked: isDay ? moment : points.at(-1),
      text: this.#chartText(period),
    });
    fill(chart, drawing);
  }

  #chartPoints(period, recorded, now) {
    if (!recorded.length) return [];
    const from = Math.max(now - period.hours * HOUR, recorded[0].time);
    const { value } = this.#station.water;
    const points = period.isHourlyMeans
      ? recorded
      : evenlySpaced(recorded, { from, to: now, count: period.readings });
    return value === undefined ? points : [...points, { time: now, value }];
  }

  #chartText(period) {
    const { hass } = this;
    return {
      label: `${this.#station.name}, ${spanText(hass, period.count, period.unit)}`,
      number: (value, decimals) => numberText(hass, value, decimals),
      nameOf: (name) => word(hass, name),
      typical: word(hass, 'typical'),
      time: (time) => (period === PERIODS[0] ? timeText(hass, time, time) : dateText(hass, time)),
    };
  }
}

/** Open the full gauge of a station over `card`, which goes on giving it `hass`. */
export function openGauge(card, { device, name }) {
  const gauge = document.createElement(GAUGE);
  card.shadowRoot.append(gauge);
  gauge.hass = card.hass;
  gauge.show(device, name);
  return gauge;
}
