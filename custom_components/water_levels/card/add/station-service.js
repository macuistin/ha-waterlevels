/** What the add screen asks the integration, over Home Assistant's own connection. */

const COMMAND = 'water_levels/stations/';

export class StationService {
  #hass;

  /** `hass` gives the newest of Home Assistant, whose connection and language are used. */
  constructor(hass) {
    this.#hass = hass;
  }

  #ask(command, more = {}) {
    const hass = this.#hass();
    return hass.callWS({ type: `${COMMAND}${command}`, language: hass.locale.language, ...more });
  }

  options() {
    return this.#ask('options');
  }

  /** The stations in a circle, or around home without one. */
  nearby(circle) {
    return this.#ask('nearby', circle);
  }

  search(name, countries) {
    return this.#ask('search', { name, countries });
  }

  add({ country, ref }) {
    return this.#ask('add', { country, ref });
  }

  remove({ unique_id: uniqueId }) {
    return this.#hass().callWS({ type: `${COMMAND}remove`, unique_id: uniqueId });
  }
}
