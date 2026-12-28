/** Markup built from text: every value is escaped unless it is markup itself. */

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

class Markup {
  constructor(text) {
    this.text = text;
  }

  toString() {
    return this.text;
  }
}

function asMarkup(value) {
  if (value === null || value === undefined || value === false) return '';
  if (value instanceof Markup) return value.text;
  if (Array.isArray(value)) return value.map(asMarkup).join('');
  return String(value).replace(/[&<>"']/g, (character) => ESCAPES[character]);
}

/** Text that is markup already, such as our own styles. Never a name or a state. */
export function trusted(text) {
  return new Markup(text);
}

const filled = new WeakMap();

/** Put markup in an element, unless it is there already: a button in it then keeps the focus. */
export function fill(element, content) {
  const text = asMarkup(content);
  if (filled.get(element) === text) return;
  filled.set(element, text);
  element.innerHTML = text;
}

/** A tagged template. Station names come from publishers and people, so they are text. */
export function markup(strings, ...values) {
  return new Markup(strings.reduce((text, part, i) => text + asMarkup(values[i - 1]) + part));
}
