/**
 * The drawing of each country's river: its hills, what stands on the horizon and its bird. They are files
 * beside the cards (`drawings/`), each read once, and only when a station of that country is drawn.
 */

const FOLDER = new URL('../drawings/', import.meta.url);

const read = new Map();
const waiting = new Map();

const isWithin = ([west, south, east, north], { latitude, longitude }) =>
  longitude >= west && longitude <= east && latitude >= south && latitude <= north;

/** The first place in the list that the station fits, so an area comes before the rest of its country. */
export function drawingName(index, station) {
  const { source, countryCode } = station;
  return index.scenes.find(
    ({ of, within }) =>
      (of === source || of === countryCode) && (!within || within.some((box) => isWithin(box, station))),
  )?.name;
}

/** Undefined until the file is read, and where it can't be. `whenRead` is then called once it is. */
function file(name, whenRead) {
  if (read.has(name)) return read.get(name);
  if (!waiting.has(name)) {
    waiting.set(name, new Set());
    fetch(new URL(name, FOLDER))
      .then((answer) => (answer.ok ? answer.json() : undefined))
      .catch(() => undefined)
      .then((content) => {
        read.set(name, content);
        if (content) for (const call of waiting.get(name)) call();
        waiting.delete(name);
      });
  }
  waiting.get(name).add(whenRead);
  return undefined;
}

/** The drawing for a station, or undefined for the plain river. */
export function drawingOf(station, whenRead) {
  if (!station.source) return undefined;
  const index = file('index.json', whenRead);
  const name = index && drawingName(index, station);
  return name ? file(`${name}.json`, whenRead) : undefined;
}
