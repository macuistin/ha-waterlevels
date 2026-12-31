/**
 * The map of the stations: our own copy of Leaflet over the tiles Home Assistant serves, so
 * the browser asks nothing of anyone else. A Home Assistant that serves no tiles has no map.
 */

const LEAFLET = new URL('../vendor/leaflet/leaflet.js', import.meta.url).href;
export const LEAFLET_STYLES = new URL('../vendor/leaflet/leaflet.css', import.meta.url).href;

const TILES = '/api/map_tiles/raster/{z}/{x}/{y}.png?token={token}';
const CREDIT = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>';
/** Home Assistant's token lasts from 30 to 60 minutes. */
const TOKEN_LASTS = 20 * 60_000;
const MOST_PINS = 200;
const NEAREST_FRAMED = 8;
const FRAMED_ZOOM = 12;
const PIN = 44;

async function tokenFrom(hass) {
  return (await hass.callWS({ type: 'map_tiles/access_token' })).token;
}

export class StationMap {
  #hass;
  #element;
  #leaflet;
  #map;
  #tiles;
  #pins;
  #timer;
  #token;
  #isMovingItself = false;
  #observer;

  /** `onPick` is told the station of a pin, `onMoved` that the person moved the map. */
  constructor(element, { hass, onPick, onMoved }) {
    this.#element = element;
    this.#hass = hass;
    this.onPick = onPick;
    this.onMoved = onMoved;
  }

  /** Whether there is a map to show: false where Home Assistant serves no tiles. */
  async start(home) {
    try {
      this.#token = await tokenFrom(this.#hass());
      await import(LEAFLET);
    } catch {
      return false;
    }
    this.#leaflet = globalThis.leaflet;
    this.#draw(home);
    return true;
  }

  #draw(home) {
    const L = this.#leaflet;
    this.#map = L.map(this.#element, { attributionControl: false, zoomControl: false });
    L.control.attribution({ prefix: false }).addTo(this.#map);
    this.#map.setView([home.latitude, home.longitude], FRAMED_ZOOM);
    this.#tiles = L.tileLayer(TILES, { token: this.#token, maxZoom: 19, attribution: CREDIT }).addTo(this.#map);
    this.#pins = L.layerGroup().addTo(this.#map);
    L.marker([home.latitude, home.longitude], {
      icon: L.divIcon({ className: 'home-pin', html: '⌂', iconSize: [28, 28] }),
      interactive: false,
    }).addTo(this.#map);
    this.#map.on('dragend zoomend', () => {
      if (!this.#isMovingItself) this.onMoved();
    });
    this.#timer = setInterval(() => this.#renewToken(), TOKEN_LASTS);
    this.#observer = new ResizeObserver(() => this.#map.invalidateSize({ pan: false }));
    this.#observer.observe(this.#element);
  }

  async #renewToken() {
    try {
      this.#tiles.options.token = await tokenFrom(this.#hass());
      this.#tiles.redraw();
    } catch {
      // The tiles already drawn stay, and the next renewal tries again
    }
  }

  /** A pin for each station. The chosen one is larger, and one already added has a tick. */
  show(stations, chosen) {
    if (!this.#map) return;
    const L = this.#leaflet;
    this.#pins.clearLayers();
    for (const station of stations.slice(0, MOST_PINS)) {
      if (station.latitude === null) continue;
      const classes = ['pin', station.added && 'added', station.unique_id === chosen && 'chosen'];
      const tick = station.added ? '✓' : '';
      const marker = L.marker([station.latitude, station.longitude], {
        icon: L.divIcon({ className: classes.filter(Boolean).join(' '), html: `<i><u>${tick}</u></i>`, iconSize: [PIN, PIN], iconAnchor: [PIN / 2, PIN - 6] }),
        title: station.name,
        zIndexOffset: station.unique_id === chosen ? 1000 : 0,
      });
      marker.on('click', () => this.onPick(station));
      this.#pins.addLayer(marker);
    }
  }

  /** Move to show these stations, the nearest of them and home for a start. */
  frame(stations, home) {
    if (!this.#map) return;
    const places = stations
      .filter(({ latitude }) => latitude !== null)
      .slice(0, NEAREST_FRAMED)
      .map(({ latitude, longitude }) => [latitude, longitude]);
    if (!places.length) return;
    if (home) places.push([home.latitude, home.longitude]);
    this.#isMovingItself = true;
    this.#map.fitBounds(places, { padding: [32, 32], maxZoom: FRAMED_ZOOM, animate: false });
    this.#isMovingItself = false;
  }

  /** The circle around what is in view, in metres. */
  get circle() {
    const centre = this.#map.getCenter();
    const radius = this.#map.distance(centre, this.#map.getBounds().getNorthEast());
    return { latitude: centre.lat, longitude: centre.wrap().lng, radius: Math.round(radius) };
  }

  destroy() {
    clearInterval(this.#timer);
    this.#observer?.disconnect();
    this.#map?.remove();
    this.#map = undefined;
  }
}
