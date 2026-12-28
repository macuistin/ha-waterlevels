/** The cards' own words, in the languages of the integration. */

import cs from './languages/cs.js';
import cy from './languages/cy.js';
import de from './languages/de.js';
import en from './languages/en.js';
import es from './languages/es.js';
import fr from './languages/fr.js';
import ga from './languages/ga.js';
import it from './languages/it.js';
import nl from './languages/nl.js';
import pl from './languages/pl.js';
import sv from './languages/sv.js';

export const LANGUAGES = { cs, cy, de, en, es, fr, ga, it, nl, pl, sv };

/** A text in the user's language, or in English where we have no translation. */
export function word(hass, key, values = {}) {
  const [language] = hass.locale.language.split('-');
  const text = (LANGUAGES[language] ?? LANGUAGES.en)[key] ?? LANGUAGES.en[key];
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name]);
}
