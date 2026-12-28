/** Numbers, times and lengths as this Home Assistant user reads them. */

const NUMBER_LOCALES = {
  comma_decimal: 'en-US',
  decimal_comma: 'de',
  space_comma: 'fr',
  quote_decimal: 'de-CH',
};

function numberLocale(locale) {
  if (locale.number_format === 'system') return undefined;
  return NUMBER_LOCALES[locale.number_format] ?? locale.language;
}

export function numberText(hass, value, decimals) {
  return new Intl.NumberFormat(numberLocale(hass.locale), {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    useGrouping: hass.locale.number_format !== 'none',
  }).format(value);
}

/** A value with its unit, on one line. */
export function withUnit(text, unit) {
  return unit ? `${text}\u00a0${unit}` : text;
}

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

function hasTwelveHours(hass) {
  const { time_format: format } = hass.locale;
  if (format === '12' || format === '24') return format === '12';
  return new Intl.DateTimeFormat(timeLocale(hass), { hour: 'numeric' }).resolvedOptions().hour12;
}

function clock(hass) {
  const options = { hour: '2-digit', minute: '2-digit' };
  // "8:26 PM" but "08:26", as Home Assistant writes them
  if (hasTwelveHours(hass)) options.hour = 'numeric';
  if (hass.locale.time_format === '12') options.hour12 = true;
  if (hass.locale.time_format === '24') options.hourCycle = 'h23';
  if (hass.locale.time_zone === 'server') options.timeZone = hass.config.time_zone;
  return options;
}

function timeLocale(hass) {
  return hass.locale.time_format === 'system' ? undefined : hass.locale.language;
}

/** The time of day, with the weekday or date for a time more than a day away. */
export function timeText(hass, time, now = Date.now()) {
  const options = clock(hass);
  const age = now - time;
  if (age >= DAY && age < 6 * DAY) options.weekday = 'short';
  if (age >= 6 * DAY) Object.assign(options, { day: 'numeric', month: 'short' });
  return new Intl.DateTimeFormat(timeLocale(hass), options).format(time);
}

export function dateText(hass, time) {
  const { timeZone } = clock(hass);
  return new Intl.DateTimeFormat(hass.locale.language, {
    day: 'numeric',
    month: 'short',
    timeZone,
  }).format(time);
}

/** "12 minutes ago", in the user's language. */
export function agoText(hass, time, now = Date.now()) {
  const age = Math.max(now - time, 0);
  const words = new Intl.RelativeTimeFormat(hass.locale.language, { style: 'short' });
  if (age < HOUR) return words.format(-Math.round(age / MINUTE), 'minute');
  if (age < 2 * DAY) return words.format(-Math.round(age / HOUR), 'hour');
  return words.format(-Math.round(age / DAY), 'day');
}

/** "24 hours" or "7 days", in the user's language. */
export function spanText(hass, count, unit) {
  const words = { style: 'unit', unit, unitDisplay: 'long' };
  return new Intl.NumberFormat(hass.locale.language, words).format(count);
}
