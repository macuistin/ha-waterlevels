/**
 * Enough of a page for a card to draw itself in: each part keeps the markup put in it and
 * what listens to it. Import it before the card, which needs these when it is loaded.
 */

const parts = new Map();

function newPart() {
  const attributes = {};
  const listeners = {};
  let inside = { of: '', parts: [] };
  return {
    // The empty elements of the markup, such as "b", which stay until the markup is replaced
    querySelectorAll(name) {
      if (inside.of !== this.innerHTML) {
        const count = this.innerHTML.split(`<${name}></${name}>`).length - 1;
        inside = { of: this.innerHTML, parts: Array.from({ length: count }, () => ({ innerHTML: '' })) };
      }
      return inside.parts;
    },
    innerHTML: '',
    querySelector: (selector) => partNamed(selector),
    hidden: false,
    style: { setProperty() {}, removeProperty() {} },
    attributes,
    setAttribute: (name, value) => { attributes[name] = value; },
    addEventListener: (type, listener) => { listeners[type] = listener; },
    send: (type, event = {}) => listeners[type]?.(event),
    showModal() {},
    focus() {},
    close() { listeners.close?.(); },
  };
}

/** The part of the card that a selector finds. */
export function partNamed(selector) {
  if (!parts.has(selector)) parts.set(selector, newPart());
  return parts.get(selector);
}

export const clearPage = () => parts.clear();

/** Resolves once what was asked for has been answered and drawn. */
export const wait = () => new Promise((resolve) => { setTimeout(resolve, 5); });

const MOST_WAITS = 200;

/** Waits for what takes several timers, which a busy computer may not run within one `wait`. */
export async function waitUntil(isTrue) {
  for (let waits = 0; waits < MOST_WAITS && !isTrue(); waits += 1) await wait();
}

globalThis.ResizeObserver = class {
  observe() {}
  disconnect() {}
};
globalThis.document = {
  documentElement: { lang: 'en' },
  fonts: { addEventListener() {}, removeEventListener() {} },
};
globalThis.location = { pathname: '/rivers' };
globalThis.cancelAnimationFrame = () => {};
globalThis.HTMLElement = class {
  isConnected = true;
  style = { setProperty() {}, removeProperty() {} };
  attachShadow() {
    this.shadowRoot = {
      childElementCount: 0,
      innerHTML: '',
      querySelector(selector) { return this.innerHTML ? partNamed(selector) : null; },
      querySelectorAll: () => [],
    };
  }
  toggleAttribute() {}
  getRootNode() { return {}; }
  remove() { this.isConnected = false; }
};

/** A browser's history, whose moves are answered a moment later, as in a browser. */
export function fakeHistory(first = null) {
  const states = [first];
  let at = 0;
  let listeners = [];
  const pages = [];
  const tell = (type, event) => {
    const told = listeners.filter((l) => l.type === type);
    listeners = listeners.filter((l) => !(l.once && told.includes(l)));
    told.forEach((l) => l.listener(event));
  };
  globalThis.window = {
    dispatchEvent: ({ type }) => pages.push([type, history.state, history.url]),
    addEventListener: (type, listener, { once } = {}) => listeners.push({ type, listener, once }),
    removeEventListener: (_, listener) => { listeners = listeners.filter((l) => l.listener !== listener); },
  };
  globalThis.history = {
    get state() { return states[at]; },
    pushState(state, _, url) { states.splice(at += 1, states.length, state); this.url = url; },
    go(steps) {
      setTimeout(() => {
        at += steps;
        tell('popstate');
      });
    },
  };
  return { tell, pages, back: () => globalThis.history.go(-1), get steps() { return at; }, get listeners() { return listeners.length; } };
}
