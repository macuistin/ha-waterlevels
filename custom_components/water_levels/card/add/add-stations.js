/**
 * The screen that finds and adds stations: a search by name, a map with a pin for each
 * station and the same stations as a list. It keeps where the person was for as long as the
 * gauge is open.
 */

import { deviceOfStation } from '../data/station.js';
import { fill, markup } from '../markup.js';
import { word } from '../words.js';
import { chosenStation, countriesButton, countryList, fullNote, stationRow } from './add-words.js';
import { LEAFLET_STYLES, StationMap } from './station-map.js';
import { StationService } from './station-service.js';

const TYPING_PAUSE = 600;
const LEAST_LETTERS = 2;
const MOST_ROWS = 50;
const WIDEST_SEARCH = 300_000;
const TOAST_FOR = 6000;

export class AddStations {
  #element;
  #hass;
  #callbacks;
  #service = new StationService(() => this.#hass);
  #map;
  #countries = [];
  #home;
  #room = { count: 0, most: null };
  /** What the last search of an area found, and what the search by name did. */
  #area = [];
  #named;
  #chosen;
  #adding = new Set();
  #addedHere = new Set();
  #asked = 0;
  #typing;
  #toastTimer;
  #added;
  #error = '';
  #isSearching = false;
  #isAwaited = false;
  #isStarted = false;
  #isPrepared = false;

  /** `onPick` and `onUnpick` follow the chosen station, so the back button can undo it. */
  constructor(element, callbacks) {
    this.#element = element;
    this.#callbacks = callbacks;
  }

  show(hass) {
    this.#hass = hass;
    if (this.#isStarted) return;
    this.#isStarted = true;
    // Once only, as a start that failed is tried again
    if (!this.#isPrepared) this.#prepare();
    this.#start();
  }

  update(hass) {
    this.#hass = hass;
    // A station just added has no gauge to open until its readings have come
    if (this.#isAwaited && !this.#isBeingRead(this.#chosen)) this.#drawStations();
  }

  #isBeingRead(station) {
    if (!station?.added || !this.#addedHere.has(station.unique_id)) return false;
    return !deviceOfStation(this.#hass, station.device_key);
  }

  #part(selector) {
    return this.#element.querySelector(selector);
  }

  #say(key, values) {
    return word(this.#hass, key, values);
  }

  #prepare() {
    this.#isPrepared = true;
    this.#element.innerHTML = markup`<link rel="stylesheet" href="${LEAFLET_STYLES}">
      <div class="warning" role="alert" hidden></div>
      <form class="search" role="search"><input type="search" class="name" enterkeyhint="search" placeholder="${this.#say('search_places')}" aria-label="${this.#say('search_places')}"></form>
      <div class="bar"><button class="countries" type="button" aria-expanded="false"></button><span class="count"></span></div>
      <div class="country-list" hidden></div>
      <div class="full" hidden></div>
      <div class="frame" hidden><div class="map" role="application" aria-label="${this.#say('map_label')}"></div><button class="area" type="button" hidden></button></div>
      <div class="sheet" hidden></div>
      <p class="status" role="status"></p>
      <div class="results"></div>
      <div class="toast" hidden role="status"></div>`;
    this.#part('form').addEventListener('submit', (event) => {
      event.preventDefault();
      this.#search();
    });
    this.#element.addEventListener('click', ({ target }) => {
      const button = target.closest('button');
      if (button) this.#clicked(button);
    });
    this.#element.addEventListener('input', (event) => this.#typed(event.target));
    this.#element.addEventListener('change', (event) => this.#ticked(event.target));
  }

  async #start() {
    this.#isSearching = true;
    this.#draw();
    try {
      const options = await this.#service.options();
      this.#countries = options.countries;
      this.#home = options.home;
      this.#room = { count: options.count, most: options.most };
    } catch {
      this.#failed();
      // So that coming back tries again
      this.#isStarted = false;
      return;
    }
    fill(this.#part('.country-list'), countryList(this.#hass, this.#countries));
    await this.#startMap();
    await this.#searchArea();
  }

  async #startMap() {
    const frame = this.#part('.frame');
    this.#map = new StationMap(this.#part('.map'), {
      hass: () => this.#hass,
      onPick: (station) => this.#pick(station),
      onMoved: () => this.#moved(),
    });
    // Leaflet measures the element, so it has to be in view first
    frame.hidden = false;
    frame.hidden = !(await this.#map.start(this.#home));
  }

  #failed() {
    this.#isSearching = false;
    this.#error = this.#say('search_failed');
    this.#draw();
  }

  /** Ask, and drop the answer if something else was asked since. */
  async #asking(question) {
    this.#asked += 1;
    const asked = this.#asked;
    this.#isSearching = true;
    this.#error = '';
    this.#draw();
    try {
      const answer = await question();
      if (asked !== this.#asked) return undefined;
      this.#isSearching = false;
      this.#error = answer.error ?? '';
      return answer.stations;
    } catch {
      if (asked === this.#asked) this.#failed();
      return undefined;
    }
  }

  async #searchArea(circle) {
    const stations = await this.#asking(() => this.#service.nearby(circle));
    if (!stations) return;
    this.#area = stations;
    this.#named = undefined;
    this.#draw();
    if (!circle) this.#map?.frame(stations, this.#home);
  }

  async #search() {
    clearTimeout(this.#typing);
    const name = this.#part('.name').value.trim();
    if (name.length < LEAST_LETTERS) {
      this.#asked += 1;
      this.#named = undefined;
      this.#isSearching = false;
      this.#error = '';
      this.#draw();
      return;
    }
    const countries = this.#countries.filter((country) => country.chosen).map(({ value }) => value);
    const stations = await this.#asking(() => this.#service.search(name, countries));
    if (!stations) return;
    this.#named = { name, stations };
    this.#chosen = undefined;
    this.#part('.area').hidden = true;
    this.#draw();
    this.#map?.frame(stations);
  }

  #typed(input) {
    if (input.matches('.filter')) {
      this.#filterCountries(input.value.toLowerCase());
    } else if (input.matches('.name')) {
      clearTimeout(this.#typing);
      this.#typing = setTimeout(() => this.#search(), TYPING_PAUSE);
    }
  }

  #filterCountries(text) {
    for (const label of this.#element.querySelectorAll('.boxes label')) {
      label.hidden = !label.textContent.toLowerCase().includes(text);
    }
  }

  #ticked(box) {
    if (box.type !== 'checkbox') return;
    const country = this.#countries.find(({ value }) => value === box.value);
    country.chosen = box.checked;
    this.#draw();
    if (this.#part('.name').value.trim()) this.#search();
  }

  #moved() {
    const area = this.#part('.area');
    const isTooWide = this.#map.circle.radius > WIDEST_SEARCH;
    area.textContent = this.#say(isTooWide ? 'zoom_in' : 'search_area');
    area.disabled = isTooWide;
    area.hidden = false;
  }

  get #stations() {
    return this.#named?.stations ?? this.#area;
  }

  #station(uniqueId) {
    return this.#stations.find((station) => station.unique_id === uniqueId) ?? this.#chosen;
  }

  #draw() {
    const hass = this.#hass;
    fill(this.#part('.countries'), countriesButton(hass, this.#countries));
    const { count, most } = this.#room;
    this.#part('.count').textContent = most === null ? '' : this.#say('station_count', { count, most });
    const full = fullNote(hass, this.#room);
    fill(this.#part('.full'), full);
    this.#part('.full').hidden = !full;
    this.#drawStations();
  }

  /** Why something could not be done, at the top, where it is seen. */
  #drawWarning() {
    const warning = this.#part('.warning');
    warning.textContent = this.#error;
    warning.hidden = !this.#error;
  }

  #drawStations() {
    this.#drawWarning();
    const hass = this.#hass;
    const stations = this.#stations;
    const chosen = this.#chosen;
    const sheet = this.#part('.sheet');
    sheet.hidden = !chosen;
    this.#isAwaited = this.#isBeingRead(chosen);
    const state = { isAdding: this.#adding.has(chosen?.unique_id), isBeingRead: this.#isAwaited };
    fill(sheet, chosen ? chosenStation(hass, chosen, this.#room, state) : '');
    const rows = chosen ? [] : stations.slice(0, MOST_ROWS);
    fill(this.#part('.results'), rows.map((station) => stationRow(hass, station, this.#room, this.#adding.has(station.unique_id))));
    this.#part('.status').textContent = this.#status(stations);
    this.#map?.show(stations, chosen?.unique_id);
  }

  #status(stations) {
    if (this.#isSearching) return this.#say('searching');
    if (this.#error || this.#chosen) return '';
    if (!stations.length) return this.#say('none_found');
    return this.#named ? this.#say('matching', { name: this.#named.name }) : this.#say('nearby');
  }

  #pick(station) {
    const wasChosen = Boolean(this.#chosen);
    this.#chosen = station;
    this.#drawStations();
    if (!wasChosen) this.#callbacks.onPick();
  }

  /** Put the chosen station down, leaving the map where it is. */
  unpick() {
    this.#chosen = undefined;
    if (this.#isStarted) this.#drawStations();
  }

  #clicked(button) {
    const { add, pick, open } = button.dataset;
    if (add) this.#add(this.#station(add));
    else if (pick) this.#pick(this.#station(pick));
    else if (open) this.#callbacks.onOpen(this.#station(open));
    else if (button.matches('.unpick')) this.#callbacks.onUnpick();
    else if (button.matches('.area')) this.#searchThisArea();
    else if (button.matches('.countries')) this.#showCountries();
    else if (button.matches('.manage')) this.#callbacks.onManage();
    else if (button.matches('.undo')) this.#undo();
  }

  #searchThisArea() {
    this.#part('.area').hidden = true;
    this.#part('.name').value = '';
    this.#searchArea(this.#map.circle);
  }

  #showCountries() {
    const list = this.#part('.country-list');
    list.hidden = !list.hidden;
    this.#part('.countries').setAttribute('aria-expanded', String(!list.hidden));
  }

  async #add(station) {
    this.#adding.add(station.unique_id);
    this.#error = '';
    this.#draw();
    try {
      const { error, count, most } = await this.#service.add(station);
      this.#room = { count, most };
      if (error) this.#error = error;
      else this.#mark(station, true);
    } catch {
      this.#error = this.#say('search_failed');
    }
    this.#adding.delete(station.unique_id);
    this.#draw();
  }

  #mark(station, isAdded) {
    station.added = isAdded;
    if (isAdded) this.#addedHere.add(station.unique_id);
    this.#added = isAdded ? station : undefined;
    this.#toast(isAdded ? station.name : undefined);
  }

  #toast(name) {
    const toast = this.#part('.toast');
    clearTimeout(this.#toastTimer);
    toast.hidden = !name;
    if (!name) return;
    fill(toast, markup`<span>${this.#say('was_added', { name })}</span><button class="undo" type="button">${this.#say('undo')}</button>`);
    this.#toastTimer = setTimeout(() => this.#toast(), TOAST_FOR);
  }

  async #undo() {
    const station = this.#added;
    if (!station) return;
    this.#toast();
    try {
      this.#room = await this.#service.remove(station);
      this.#mark(station, false);
    } catch {
      this.#error = this.#say('search_failed');
    }
    this.#draw();
  }

  destroy() {
    clearTimeout(this.#typing);
    clearTimeout(this.#toastTimer);
    this.#map?.destroy();
  }
}
