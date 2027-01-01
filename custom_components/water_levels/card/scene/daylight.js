/** The light at a gauge: how high the sun stands there, and the colours that go with it. */

const RADIANS = Math.PI / 180;
const DAY = 86_400_000;
/** Noon on 1 January 2000, which the astronomical formulae count from. */
const EPOCH = Date.UTC(2000, 0, 1, 12);

/** The sun's height above the horizon in degrees, good to about half a degree. */
export function sunAltitude(latitude, longitude, time) {
  const days = (time - EPOCH) / DAY;
  const anomaly = (357.529 + 0.98560028 * days) * RADIANS;
  const meanLongitude = 280.459 + 0.98564736 * days;
  const sunLongitude =
    (meanLongitude + 1.915 * Math.sin(anomaly) + 0.02 * Math.sin(2 * anomaly)) * RADIANS;
  const tilt = 23.439 * RADIANS;
  const declination = Math.asin(Math.sin(tilt) * Math.sin(sunLongitude));
  const rightAscension = Math.atan2(Math.cos(tilt) * Math.sin(sunLongitude), Math.cos(sunLongitude));
  const siderealDegrees = 280.46061837 + 360.98564736629 * days + longitude;
  const hourAngle = siderealDegrees * RADIANS - rightAscension;
  const height =
    Math.sin(latitude * RADIANS) * Math.sin(declination) +
    Math.cos(latitude * RADIANS) * Math.cos(declination) * Math.cos(hourAngle);
  return Math.asin(height) / RADIANS;
}

const NIGHT = {
  skyTop: '#07161e', skyMiddle: '#0c2835', skyLow: '#1b4657',
  farHill: '#123442', nearHill: '#0d2732',
  waterTop: '#0e3f50', waterDeep: '#082b38', glint: '#6fb3c6', disc: '#e9f1ee',
};
const DUSK = {
  skyTop: '#1d3a54', skyMiddle: '#5b5470', skyLow: '#f2a36c',
  farHill: '#6b566e', nearHill: '#3b4457',
  waterTop: '#3d6780', waterDeep: '#1c4a60', glint: '#ffcfa3', disc: '#ffd9a8',
};
const DAYLIGHT = {
  skyTop: '#0f5c76', skyMiddle: '#2a7690', skyLow: '#bfe0e4',
  farHill: '#7fb0a6', nearHill: '#4e8a72',
  waterTop: '#2f93ad', waterDeep: '#0b6e86', glint: '#d5f1f5', disc: '#ffe9a8',
};
/** A reading too old to trust: the picture loses its colour, so no one takes it for now. */
const FADED = {
  skyTop: '#2e3334', skyMiddle: '#4a5051', skyLow: '#9ca3a3',
  farHill: '#7c8484', nearHill: '#626a6a',
  waterTop: '#6f7878', waterDeep: '#4a5253', glint: '#d9dede', disc: '#e4e4df',
};

/** What each light lays over the colours of a country's drawing. */
const VEILS = new Map([
  [NIGHT, { colour: '#0d2732', alpha: 0.66 }],
  [DUSK, { colour: '#54405f', alpha: 0.34 }],
  [DAYLIGHT, { colour: '#54405f', alpha: 0 }],
  [FADED, { colour: '#626a6a', alpha: 0.75 }],
]);

/** Each light and the height of the sun it is for, lowest first. */
const LIGHTS = [
  { altitude: -10, colours: NIGHT },
  { altitude: -1, colours: DUSK },
  { altitude: 9, colours: DAYLIGHT },
];

function channels(colour) {
  return [1, 3, 5].map((at) => Number.parseInt(colour.slice(at, at + 2), 16));
}

function mix(from, to, part) {
  const other = channels(to);
  const mixed = channels(from).map((value, i) => Math.round(value + (other[i] - value) * part));
  return `#${mixed.map((value) => value.toString(16).padStart(2, '0')).join('')}`;
}

/** The two lights the sun is between, and how far it is from the first to the second. */
function lightsAround(altitude) {
  const above = LIGHTS.findIndex((light) => altitude < light.altitude);
  if (above === 0) return { from: NIGHT, to: NIGHT, part: 0 };
  if (above === -1) return { from: DAYLIGHT, to: DAYLIGHT, part: 0 };
  const [lower, upper] = [LIGHTS[above - 1], LIGHTS[above]];
  const part = (altitude - lower.altitude) / (upper.altitude - lower.altitude);
  return { from: lower.colours, to: upper.colours, part };
}

function coloursFor({ from, to, part }) {
  if (from === to) return from;
  return Object.fromEntries(Object.keys(from).map((name) => [name, mix(from[name], to[name], part)]));
}

function veilFor({ from, to, part }) {
  const [lower, upper] = [VEILS.get(from), VEILS.get(to)];
  return {
    colour: mix(lower.colour, upper.colour, part),
    alpha: lower.alpha + (upper.alpha - lower.alpha) * part,
  };
}

const SUNSET_ENDS = -6;

/** The light of a scene: its colours, how clear the stars are, and what is in the sky. */
export function lightAt({ latitude, longitude }, time, { faded = false } = {}) {
  const altitude = sunAltitude(latitude, longitude, time);
  const around = faded ? { from: FADED, to: FADED, part: 0 } : lightsAround(altitude);
  return {
    altitude,
    colours: coloursFor(around),
    veil: veilFor(around),
    stars: faded ? 0 : Math.min(Math.max((-altitude - 2) / 8, 0), 1),
    isMoon: altitude < SUNSET_ENDS,
  };
}
