/** The full gauge of one station, which opens over the dashboard when a card is tapped. */

import { AddStations } from './add/add-stations.js';
import { BackButton } from './back-button.js';
import { CardElement } from './card-element.js';
import { evenlySpaced, readHistory, readHourlyMeans, recentSeries, valueAt } from './data/history.js';
import { agoText, dateText, numberText, spanText, timeText } from './data/number-text.js';
import { otherSensors, textThen } from './data/station-details.js';
import { stationThen } from './data/station-then.js';
import { drawingOf } from './data/drawings.js';
import { deviceOfStation, readStation, stageOf, stationDevices, stationStates } from './data/station.js';
import { GAUGE_STYLES } from './gauge-styles.js';
import { about, factFrame, facts, officialWarnings, whyNoHistory, wordsNow, wordsThen, yourLevels } from './gauge-words.js';
import { ICONS } from './icons.js';
import { fill, markup, trusted } from './markup.js';
import { moreInfoClosed, showMoreInfo } from './more-info.js';
import { goToPage } from './navigate.js';
import { Replay } from './replay.js';
import { lightAt } from './scene/daylight.js';
import { gaugeScene, roomForWords } from './scene/gauge-scene.js';
import { levelChart } from './scene/level-chart.js';
import { StationLines } from './station-lines.js';
import { valueText } from './station-words.js';
import { WordsRoom } from './words-room.js';
import { word } from './words.js';

export const GAUGE = 'water-levels-gauge';

const HOUR = 3_600_000;
const DAY_HOURS = 24;
const CHART_HEIGHT = 230;
const SETTINGS_PAGE = '/config/integrations/integration/water_levels';
/** Home Assistant keeps states for ten days as a rule, and hourly means for good. */
const PERIODS = [
  { hours: DAY_HOURS, count: 24, unit: 'hour', readings: 97 },
  { hours: 7 * DAY_HOURS, count: 7, unit: 'day', readings: 337 },
  { hours: 30 * DAY_HOURS, count: 30, unit: 'day', isHourlyMeans: true },
];

export class Gauge extends CardElement {
  /** The station it was opened for, and the name that card gave it. */
  #openedFor;
  #device;
  #station;
  #lines;
  #adding;
  /**
   * What is open, the first under the last: a station, the list, the add screen, a station
   * chosen on it, and one opened from there. The back button takes off the last.
   */
  #views = [{ view: 'station' }];
  #period = PERIODS[0];
  /** The recorded points of each period that has been asked for. */
  #points = new Map();
  /** The last day of the station's other sensors, by entity id. */
  #sensorPoints = {};
  #replay = new Replay(() => this.#drawMoment());
  #backButton = new BackButton((open) => (open ? this.#backTo(open) : this.#close()));
  #wordsRoom = new WordsRoom();
  #openedAt = performance.now();
  /** Whether it is out of sight while Home Assistant's dialog about a reading is open. */
  #isAway = false;
  /** The page to go to once this has closed. */
  #leadsTo;

  /** Which station, and the name a card gave it. */
  show(device, name) {
    this.#openedFor = { device, name };
    this.#device = device;
    this.#views = [{ view: 'station', device }];
    this.redraw();
    this.#dialog.showModal();
    this.#backButton.opened();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this.#replay.stop();
    this.#adding?.destroy();
    this.#backButton.forget();
  }

  get #view() {
    return this.#views.at(-1).view;
  }

  get #isListing() {
    return this.#view === 'list';
  }

  get #isAdding() {
    return this.#view === 'add' || this.#view === 'chosen';
  }

  statesShown(hass) {
    if (!this.#device) return [];
    const devices = this.#isListing ? stationDevices(hass) : [this.#device];
    return devices.flatMap((device) => stationStates(hass, device));
  }

  isReady() {
    return Boolean(this.#device);
  }

  draw() {
    this.#prepare();
    this.toggleAttribute('dark', this.hass.themes?.darkMode === true);
    const station = readStation(this.hass, this.#device);
    if (station) this.#station = { ...station, name: this.#ownName || station.name };
    // Adding a station loads the integration again, which takes every reading away for a moment
    else if (this.#view === 'station') {
      this.#dialog.close();
      return;
    }
    this.#drawHeader();
    if (this.#isAdding) this.#adding.update(this.hass);
    else if (this.#isListing) this.#lines.show(this.hass, stationDevices(this.hass), this.#device);
    else this.#drawStation();
  }

  /** The name the card gave the station it opened. The others go by their own. */
  get #ownName() {
    return this.#device === this.#openedFor.device ? this.#openedFor.name : undefined;
  }

  #drawHeader() {
    const titles = { list: 'all_stations', add: 'add_station', chosen: 'add_station' };
    const key = titles[this.#view];
    fill(this.#part('h2'), markup`${key ? word(this.hass, key) : this.#station.name}`);
    const isAdmin = this.hass.user?.is_admin === true;
    const isStation = this.#view === 'station';
    const button = this.#part('.stations');
    button.hidden = this.#isAdding || (!isAdmin && stationDevices(this.hass).length < 2);
    button.setAttribute('aria-pressed', String(this.#isListing));
    this.#drawClose();
    this.#part('.settings').hidden = !this.#isListing || !isAdmin;
    this.#part('.add-station').hidden = !this.#isListing || !isAdmin;
    this.#part('.source').hidden = !isStation;
    this.#part('.lines').hidden = !this.#isListing;
    this.#part('.adding').hidden = !this.#isAdding;
    this.#part('.body').hidden = !isStation;
  }

  /** A cross on the station and the list, and an arrow where it goes back a step. */
  #drawClose() {
    const button = this.#part('.close');
    const isBack = this.#views.some(({ view }) => view === 'add');
    fill(button, isBack ? ICONS.back : ICONS.close);
    button.setAttribute('aria-label', word(this.hass, isBack ? 'back' : 'close'));
  }

  #drawStation() {
    fill(this.#part('.about'), about(this.hass, this.#station));
    fill(this.#part('.official'), officialWarnings(this.hass, this.#station));
    fill(this.#part('.numbers'), yourLevels(this.hass, this.#station));
    fill(this.#part('.start'), markup`${agoText(this.hass, Date.now() - DAY_HOURS * HOUR)}`);
    this.#drawPeriods();
    this.#drawMoment();
    this.#load(PERIODS[0]);
    this.#load(this.#period);
    this.#loadSensors();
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
          <button class="stations" type="button" aria-label="${say('all_stations')}">${ICONS.list}<span>${say('all_stations')}</span></button>
          <button class="round settings" type="button" aria-label="${say('settings')}" title="${say('settings')}" hidden>${ICONS.settings}</button>
          <button class="round source" type="button" aria-expanded="false" aria-label="${say('about')}">${ICONS.about}</button>
        </header>
        <div class="about" hidden></div>
        <div class="lines" hidden></div>
        <button class="add-station" type="button" hidden>+ ${say('add_station')}</button>
        <div class="adding" hidden></div>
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
            <div class="panel official"></div>
            <div class="panel"><div class="periods"></div><div class="history"></div></div>
            <div class="panel rows"></div>
            <div class="panel numbers"></div>
          </section>
        </div>
      </dialog>`;
    this.#lines = new StationLines(this.#part('.lines'));
    this.#adding = new AddStations(this.#part('.adding'), {
      onPick: () => this.#open({ view: 'chosen' }),
      onUnpick: () => this.#goBack(),
      onOpen: (found) => this.#openFound(found),
      onManage: () => this.#openSettings(),
    });
    this.#listen();
    this.watchSizeOf(this.#dialog);
  }

  #listen() {
    const dialog = this.#dialog;
    dialog.addEventListener('close', () => this.#leave());
    // Home Assistant has shortcuts on single letters, which would open things behind this
    dialog.addEventListener('keydown', (event) => event.stopPropagation());
    dialog.addEventListener('click', (event) => this.#clicked(event));
    this.#part('input[type="range"]').addEventListener('input', (event) => this.#slide(event.target));
  }

  #clicked({ target }) {
    const button = target.closest('button');
    if (target === this.#dialog) this.#dialog.close();
    else if (button?.matches('.close')) this.#closeOrBack();
    else if (button?.matches('.add-station')) this.#openAdding();
    else if (button?.matches('.stations')) this.#listOrStation();
    else if (button?.matches('.settings')) this.#openSettings();
    else if (button?.dataset.device) this.#chooseStation(button.dataset.device);
    else if (button?.matches('.source')) this.#showAbout(this.#part('.about').hidden);
    else if (button?.matches('.play')) this.#playOrStop();
    else if (button?.dataset.period) this.#choosePeriod(PERIODS[button.dataset.period]);
    else if (button?.dataset.entity) this.#openEntity(button.dataset.entity);
  }

  #listOrStation() {
    if (this.#isListing) {
      this.#goBack();
      return;
    }
    this.#replay.stop();
    this.#showAbout(false);
    this.#open({ view: 'list' });
  }

  #openAdding() {
    this.#open({ view: 'add' });
    this.#adding.show(this.hass);
  }

  /** Another view over this one, which the back button takes off again. */
  #open(view) {
    this.#views.push(view);
    this.#backButton.opened();
    // The map stays where it is when a pin is tapped
    if (view.view === 'chosen') this.redraw();
    else this.#drawFromTop();
  }

  #goBack() {
    this.#backButton.closedLast();
    this.#backTo(this.#views.length - 1);
  }

  /** Leave the first `count` views open. */
  #backTo(count) {
    if (this.#views.length <= count) return;
    const closed = this.#views.splice(count);
    const top = this.#views.at(-1);
    if (closed.some(({ view }) => view === 'chosen') && top.view !== 'chosen') this.#adding.unpick();
    if (top.view === 'station') this.#setDevice(top.device);
    if (closed.every(({ view }) => view === 'chosen')) this.redraw();
    else this.#drawFromTop();
  }

  #closeOrBack() {
    if (this.#views.some(({ view }) => view === 'add')) this.#goBack();
    else this.#dialog.close();
  }

  #setDevice(device) {
    if (device === this.#device) return;
    this.#device = device;
    this.#points = new Map();
    this.#sensorPoints = {};
    this.#period = PERIODS[0];
    this.#wordsRoom = new WordsRoom();
    this.#replay = new Replay(() => this.#drawMoment());
    // Until the recorder answers, the chart would be the other river's
    fill(this.#part('.history'), '');
  }

  #chooseStation(device) {
    this.#views[0].device = device;
    this.#goBack();
    this.#setDevice(device);
    this.redraw();
    // The line that had the focus is gone
    this.#part('.stations').focus();
  }

  /** The gauge of a station found on the add screen, which going back returns to. */
  #openFound({ device_key: key }) {
    const device = deviceOfStation(this.hass, key);
    if (!device) return;
    this.#setDevice(device);
    this.#open({ view: 'station', device });
  }

  #drawFromTop() {
    this.redraw();
    this.#dialog.scrollTop = 0;
  }

  #close() {
    if (this.#isAway) this.remove();
    else this.#dialog.close();
  }

  async #leave() {
    if (this.#isAway) return;
    this.#replay.stop();
    await this.#backButton.closed();
    this.remove();
    if (this.#leadsTo) goToPage(this.#leadsTo);
  }

  /** The integration's own page, where stations are added and removed. */
  #openSettings() {
    this.#leadsTo = SETTINGS_PAGE;
    this.#dialog.close();
  }

  /**
   * Home Assistant's own dialog can't show over this one, so this one makes way for it and
   * comes back after it, as it was. Its step in the history stays, under that of the other.
   */
  async #openEntity(entityId) {
    const { scrollTop } = this.#dialog;
    this.#replay.stop();
    this.#isAway = true;
    this.#dialog.close();
    const closed = moreInfoClosed();
    showMoreInfo(this.getRootNode().host, entityId);
    const isSamePage = await closed;
    if (!this.isConnected) return;
    if (isSamePage) this.#comeBack(entityId, scrollTop);
    else this.remove();
  }

  #comeBack(entityId, scrollTop) {
    this.#isAway = false;
    this.#dialog.showModal();
    this.redraw();
    this.#part(`[data-entity="${entityId}"]`)?.focus({ preventScroll: true });
    this.#dialog.scrollTop = scrollTop;
  }

  #showAbout(isShown) {
    this.#part('.about').hidden = !isShown;
    this.#part('.source').setAttribute('aria-expanded', String(isShown));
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
    const isOfAnother = entityId !== this.#station.water.entityId;
    if (isOfAnother || points === this.#points.get(period)) return;
    this.#points.set(period, points);
    this.#drawMoment();
  }

  /** What the other sensors read during the last day, for the replay. */
  async #loadSensors() {
    const { id } = this.#station;
    const entityIds = otherSensors(this.hass, this.#station).map(({ entityId }) => entityId);
    if (!entityIds.length) return;
    const points = await readHistory(this.hass, entityIds, DAY_HOURS).catch(() => undefined);
    if (!points || id !== this.#station.id || points === this.#sensorPoints) return;
    this.#sensorPoints = points;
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
    if (!this.#station || this.#isListing) return;
    const moment = this.#moment;
    this.#drawHero(moment);
    this.#drawFacts(moment);
    this.#drawReplay(moment);
    this.#drawChart(moment);
  }

  #drawingRead = () => this.redraw();

  #drawHero(moment) {
    const { hass } = this;
    const station = this.#station;
    const hero = this.#part('.hero');
    const { offsetWidth: width, offsetHeight: height } = hero;
    if (!width) return;
    const unread = station.water.stale || station.water.value === undefined;
    // The picture is new at every step of a replay, and its waves go on where they were
    this.style.setProperty('--waves-began', `${this.#openedAt - performance.now()}ms`);
    const inPicture = {
      size: { width, height },
      station,
      drawing: drawingOf(station, this.#drawingRead),
      values: moment.series.map((reading) => reading.value),
      nameOf: (name) => word(hass, name),
    };
    const picture = gaugeScene({
      ...inPicture,
      value: moment.value,
      stage: moment.stage,
      light: lightAt(station, moment.time, { faded: unread }),
      numberText: (value, decimals) => numberText(hass, value, decimals),
    });
    const words = this.#replay.isNow || station.isSilent ? wordsNow(hass, station) : wordsThen(hass, this.#stationAt(moment), moment.time);
    fill(hero, markup`${picture}${words}`);
    this.#wordsRoom.fit(hero, roomForWords(inPicture));
  }

  /** The station as it is now, or as it was at the moment of a replay. */
  #stationAt(moment) {
    return this.#replay.isNow ? this.#station : stationThen(this.#station, moment, this.#sensorPoints);
  }

  #drawFacts(moment) {
    const textOf = this.#replay.isNow ? undefined : textThen(this.#sensorPoints, moment.time);
    const known = facts(this.hass, this.#stationAt(moment), textOf);
    const rows = this.#part('.rows');
    fill(rows, known.map(factFrame));
    rows.querySelectorAll('b').forEach((title, i) => fill(title, markup`${known[i].title}`));
  }

  #drawReplay({ value, time }) {
    const { hass } = this;
    const { isPlaying, isNow, position } = this.#replay;
    const slider = this.#part('input[type="range"]');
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
    if (this.#station.isSilent) {
      fill(chart, markup`<span class="message">${whyNoHistory(this.hass, this.#station)}</span>`);
      return;
    }
    // Until the recorder answers, what was there stays
    if (!width || !recorded) return;
    const now = moment.series.at(-1).time;
    const points = this.#chartPoints(period, recorded, now);
    if (points.length < 2) {
      fill(chart, markup`<span class="message">${whyNoHistory(this.hass, this.#station)}</span>`);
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
