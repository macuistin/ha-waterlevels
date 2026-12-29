/** The cards' own words, in the languages of the integration. */

import bg from './languages/bg.js';
import ca from './languages/ca.js';
import cs from './languages/cs.js';
import cy from './languages/cy.js';
import da from './languages/da.js';
import de from './languages/de.js';
import en from './languages/en.js';
import es from './languages/es.js';
import et from './languages/et.js';
import fi from './languages/fi.js';
import fr from './languages/fr.js';
import ga from './languages/ga.js';
import is from './languages/is.js';
import it from './languages/it.js';
import ja from './languages/ja.js';
import lt from './languages/lt.js';
import lv from './languages/lv.js';
import nb from './languages/nb.js';
import nl from './languages/nl.js';
import pl from './languages/pl.js';
import ptBR from './languages/pt-BR.js';
import sl from './languages/sl.js';
import sv from './languages/sv.js';
import zhHant from './languages/zh-Hant.js';

/** By the codes of Home Assistant, which gives a Latin American its Spanish under a code of its own. */
export const LANGUAGES = {
  bg,
  ca,
  cs,
  cy,
  da,
  de,
  en,
  es,
  et,
  fi,
  fr,
  ga,
  is,
  it,
  ja,
  lt,
  lv,
  nb,
  nl,
  pl,
  sl,
  sv,
  'es-419': es,
  'pt-BR': ptBR,
  'zh-Hant': zhHant,
};

/** A text in the user's language, or in English where we have no translation. */
export function word(hass, key, values = {}) {
  const { language } = hass.locale;
  const words = LANGUAGES[language] ?? LANGUAGES[language.split('-')[0]] ?? LANGUAGES.en;
  const text = words[key] ?? LANGUAGES.en[key];
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name]);
}
