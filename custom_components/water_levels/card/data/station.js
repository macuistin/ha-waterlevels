/** A river station as Home Assistant knows it: its device, entities and their states. */

import { convertLength } from './length.js';

const PLATFORM = 'water_levels';
/** A river moves by centimetres: a third decimal is noise on a card. */
const MOST_DECIMALS = 2;
export const NO_STATE = new Set(['unavailable', 'unknown']);

export const FLOOD_LEVELS = ['watch', 'alert', 'serious'];

/** The water of a station. A station with neither is a country, or a sensor on its own. */
const WATER = ['water_level', 'discharge'];

/** Our entities by device, for each list of entities Home Assistant has given. */
const indexes = new WeakMap();

/**
 * Home Assistant gives a new list whenever an entity changes, and the same one otherwise. So a
 * home's thousands of entities are looked through once, not at every state that changes.
 */
function entitiesByDevice(hass) {
  if (!indexes.has(hass.entities)) {
    const index = new Map();
    for (const entity of Object.values(hass.entities)) {
      if (entity.platform !== PLATFORM) continue;
      if (!index.has(entity.device_id)) index.set(entity.device_id, []);
      index.get(entity.device_id).push(entity);
    }
    indexes.set(hass.entities, index);
  }
  return indexes.get(hass.entities);
}

export function stationEntities(hass, deviceId) {
  return entitiesByDevice(hass).get(deviceId) ?? [];
}

export function entitiesByKey(hass, deviceId) {
  const found = {};
  for (const entity of stationEntities(hass, deviceId)) {
    // Low Water is a sensor and a number, but their keys differ, so a key is enough
    if (entity.translation_key) found[entity.translation_key] ??= entity;
  }
  return found;
}

/** The ids of every device that is a river station, by name. */
export function stationDevices(hass) {
  const name = (id) => deviceName(hass.devices[id]);
  const hasWater = (entities) => entities.some((entity) => WATER.includes(entity.translation_key));
  return [...entitiesByDevice(hass)]
    .filter(([id, entities]) => hass.devices[id] && hasWater(entities))
    .map(([id]) => id)
    .sort((a, b) => name(a).localeCompare(name(b), hass.locale.language));
}

/** The id of the device of the station with a key, or undefined while it has none yet. */
export function deviceOfStation(hass, key) {
  return stationDevices(hass).find((id) =>
    hass.devices[id].identifiers?.some(([domain, value]) => domain === 'water_levels' && value === key),
  );
}

/** The station an entity belongs to, or undefined for any other entity. */
export function deviceOfEntity(hass, entityId) {
  const deviceId = hass.entities[entityId]?.device_id;
  return stationDevices(hass).includes(deviceId) ? deviceId : undefined;
}

export function deviceName(device) {
  return device?.name_by_user || device?.name || '';
}

/** Two decimals for a small flow and none for a large one, as publishers write them. */
function decimalsOf(entity, value) {
  const most = Math.min(entity.display_precision ?? MOST_DECIMALS, MOST_DECIMALS);
  if (entity.translation_key !== 'discharge') return most;
  if (value >= 100) return 0;
  return value >= 10 ? Math.min(most, 1) : most;
}

/** One measurement now, or undefined where the station has none. */
export function measurement(hass, entity) {
  const state = entity && hass.states[entity.entity_id];
  if (!state) return undefined;
  const value = NO_STATE.has(state.state) ? undefined : Number(state.state);
  return {
    entityId: entity.entity_id,
    value: Number.isFinite(value) ? value : undefined,
    unit: state.attributes.unit_of_measurement ?? '',
    decimals: decimalsOf(entity, value),
    stale: state.attributes.stale === true,
    reportedAt: state.attributes.last_reported
      ? Date.parse(state.attributes.last_reported)
      : undefined,
  };
}

/** A level someone set, in the unit the water level is shown in. */
function chosenLevel(hass, entity, unit) {
  const level = measurement(hass, entity);
  if (level?.value === undefined) return undefined;
  return { value: convertLength(level.value, level.unit, unit), entityId: level.entityId };
}

/**
 * The levels that are set, highest first. The lowest of the three flood levels is Watch
 * whichever number it is in, as it is for the Flood Stage sensor.
 */
function chosenLevels(hass, entities, unit) {
  const flood = FLOOD_LEVELS.map((name) => chosenLevel(hass, entities[`${name}_level`], unit));
  const names = FLOOD_LEVELS.filter((_, i) => flood[i]);
  const levels = flood
    .filter(Boolean)
    .sort((a, b) => a.value - b.value)
    .map((level, i) => ({ ...level, name: names[i] }));
  const low = chosenLevel(hass, entities.low_water_level, unit);
  return [...levels.reverse(), ...(low ? [{ ...low, name: 'low' }] : [])];
}

/** The stage of a level, by the levels that are set: normal, low, watch, alert or serious. */
export function stageOf(levels, value) {
  if (value === undefined) return 'normal';
  const reached = levels.find((level) => level.name !== 'low' && value >= level.value);
  if (reached) return reached.name;
  const low = levels.find((level) => level.name === 'low');
  return low && value <= low.value ? 'low' : 'normal';
}

/** A change this small, in metres an hour, is steady: 2 cm in two hours. */
const STEADY_RATE = 0.01;

/** Rising, falling or steady. Only some sources say it in a word; the others give a rate. */
function trendOf(hass, entities, water) {
  const said = hass.states[water.entityId].attributes.trend;
  const rate = measurement(hass, entities.water_level_trend)?.value;
  if (said || rate === undefined) return said;
  if (Math.abs(rate) <= STEADY_RATE) return 'steady';
  return rate > 0 ? 'rising' : 'falling';
}

function typicalLevel(hass, entities, unit) {
  const metres = hass.states[entities.flood_stage?.entity_id]?.attributes.typical_level_m;
  return metres === undefined ? undefined : convertLength(metres, 'm', unit);
}

function place(hass, state) {
  const { latitude, longitude } = state?.attributes ?? {};
  return latitude === undefined
    ? { latitude: hass.config.latitude, longitude: hass.config.longitude }
    : { latitude, longitude };
}

/** The least a picture of this water spans, so that a calm river looks calm. */
function leastSpan(water, isLevel) {
  return isLevel ? convertLength(0.5, 'm', water.unit) : Math.max(water.value ?? 0, 0.1) / 2;
}

/**
 * The official warnings about water, in the words of whoever issued them, or undefined for a
 * station with no such entity. `isKnown` is false when nobody could tell, which is not "none".
 */
function officialWarnings(hass, entity) {
  const state = entity && hass.states[entity.entity_id];
  if (!state) return undefined;
  const { warnings = [], issued_by: issuer = '', issuer_page: page } = state.attributes;
  return {
    entityId: entity.entity_id,
    isKnown: !NO_STATE.has(state.state),
    issuer,
    page: page?.startsWith('https://') ? page : undefined,
    inForce: state.state === 'on' ? warnings.filter((warning) => warning.about_water) : [],
  };
}

/** Everything a card shows of a station, or undefined where the device is not one. */
export function readStation(hass, deviceId) {
  const device = hass.devices[deviceId];
  const entities = entitiesByKey(hass, deviceId);
  // Where a gauge publishes only its flow, the flow is what its card shows
  const water = measurement(hass, entities.water_level) ?? measurement(hass, entities.discharge);
  if (!device || !water) return undefined;
  const isLevel = water.entityId === entities.water_level?.entity_id;
  const levels = isLevel ? chosenLevels(hass, entities, water.unit) : [];
  const state = hass.states[water.entityId];
  const staleness = hass.states[entities.data_stale?.entity_id];
  const isSilent = water.value === undefined && staleness?.state === 'on';
  // A day, as the publisher gives it: noon keeps it that day in every time zone near the gauge
  const since = isSilent ? Date.parse(`${staleness.attributes?.quiet_since}T12:00:00Z`) : NaN;
  return {
    id: deviceId,
    name: deviceName(device),
    water,
    // A gauge added while it was silent has no reading to be old, only this
    isSilent,
    quietSince: Number.isFinite(since) ? since : undefined,
    isLevel,
    levels,
    leastSpan: leastSpan(water, isLevel),
    stage: stageOf(levels, water.value),
    trend: isLevel ? trendOf(hass, entities, water) : undefined,
    typical: isLevel ? typicalLevel(hass, entities, water.unit) : undefined,
    temperature: measurement(hass, entities.water_temperature ?? entities.temperature),
    flow: isLevel ? measurement(hass, entities.discharge) : undefined,
    official: officialWarnings(hass, entities.official_warning),
    // Which country's river the picture is of
    source: state?.attributes.source,
    countryCode: state?.attributes.country_code,
    ...place(hass, state),
  };
}

/** The states a station's card depends on, to tell whether it must be drawn again. */
export function stationStates(hass, deviceId) {
  return stationEntities(hass, deviceId).map((entity) => hass.states[entity.entity_id]);
}
