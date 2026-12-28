/**
 * An open page keeps the cards it began with, since a browser never lets an element be
 * defined again. The companion app keeps its page open for days, so after an update it would
 * go on showing the old cards. This loads the page again once newer ones are listed.
 */

const RUNNING = 'RUNNING';
const VERSIONED = /\/water_levels\/card\/(?!latest\/)[^/]+\/water-levels-cards\.js$/;
const RELOADED_FOR = 'water-levels-reloaded-for';

const pathOf = (url) => url.split('?')[0];

/** A person who is changing the dashboard would lose their work. */
const isEditing = (page) => new URLSearchParams(page.location.search).has('edit');

export class NewerCards {
  #loaded;
  #page;
  #config;
  #newer;

  /** `loaded` is the address these cards came from, `page` the browser's window. */
  constructor(loaded, page) {
    this.#loaded = pathOf(loaded);
    this.#page = page;
  }

  /** Home Assistant hands out a new `config` when it has restarted and when it is reached again. */
  async look(hass) {
    if (this.#newer) this.#reload();
    if (hass.config === this.#config || hass.config?.state !== RUNNING) return;
    this.#config = hass.config;
    if (!VERSIONED.test(this.#loaded)) return;
    this.#newer = await this.#listedInstead(hass);
    if (this.#newer) this.#reload();
  }

  /** The address listed now, where it is not the one these cards came from. */
  async #listedInstead(hass) {
    const resources = await hass.callWS({ type: 'lovelace/resources' }).catch(() => []);
    const listed = resources.map(({ url }) => pathOf(url)).filter((url) => VERSIONED.test(url));
    return listed.some((url) => this.#loaded.endsWith(url)) ? undefined : listed[0];
  }

  /** Once for each version, so a page that cannot get the new cards does not reload for ever. */
  #reload() {
    if (isEditing(this.#page)) return;
    const newer = this.#newer;
    this.#newer = undefined;
    try {
      if (this.#page.sessionStorage.getItem(RELOADED_FOR) === newer) return;
      this.#page.sessionStorage.setItem(RELOADED_FOR, newer);
    } catch {
      return; // With no storage there is no telling whether it has reloaded already
    }
    this.#page.location.reload();
  }
}
