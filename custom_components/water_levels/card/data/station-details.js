/** What the full gauge shows of a station beside its level. */

import { deviceName, entitiesByKey, FLOOD_LEVELS, measurement, NO_STATE, stationEntities } from './station.js';
import { valueThen } from './station-then.js';

/** The numbers that hold a person's levels, those with no value too, so they can be set. */
export function levelNumbers(hass, station) {
  const entities = entitiesByKey(hass, station.id);
  const named = new Map(station.levels.map((level) => [level.entityId, level.name]));
  return [...FLOOD_LEVELS, 'low']
    .map((name) => {
      const number = measurement(hass, entities[name === 'low' ? 'low_water_level' : `${name}_level`]);
      return number && { ...number, name: named.get(number.entityId) ?? name };
    })
    .filter(Boolean);
}

function sensorName(hass, entity, state) {
  if (entity.name) return entity.name;
  const device = deviceName(hass.devices[entity.device_id]);
  const name = state.attributes.friendly_name ?? entity.entity_id;
  return name.startsWith(`${device} `) ? name.slice(device.length + 1) : name;
}

/** What a sensor says now. */
const textNow = (hass, state) => hass.formatEntityState(state);

/** What a sensor said at a time of the last day, by its recorded points. */
export function textThen(recorded, time) {
  return (hass, state) => {
    const value = valueThen(recorded[state.entity_id], time);
    return value === undefined ? '–' : hass.formatEntityState(state, String(value));
  };
}

/** What an observer saw of the river, which is a word and not a number. */
const SEEN_BY_AN_OBSERVER = new Set(['ice_cover']);

function hasReading(entity, state) {
  if (SEEN_BY_AN_OBSERVER.has(entity.translation_key)) return !NO_STATE.has(state.state);
  return state.attributes.state_class === 'measurement' && Number.isFinite(Number(state.state));
}

/** The station's other measurements, without those that are about the gauge itself. */
export function otherSensors(hass, station, textOf = textNow) {
  return stationEntities(hass, station.id)
    .map((entity) => ({ entity, state: hass.states[entity.entity_id] }))
    .filter(
      ({ entity, state }) =>
        state &&
        hasReading(entity, state) &&
        !entity.entity_category &&
        !entity.hidden &&
        entity.entity_id !== station.water.entityId,
    )
    .map(({ entity, state }) => ({
      entityId: entity.entity_id,
      key: entity.translation_key,
      name: sensorName(hass, entity, state),
      text: textOf(hass, state),
    }));
}

function webAddress(address) {
  return address?.startsWith('https://') ? address : undefined;
}

/** Whose readings these are. */
export function sourceOf(hass, station) {
  const device = hass.devices[station.id];
  return {
    publisher: device.manufacturer,
    page: webAddress(device.configuration_url),
    credit: hass.states[station.water.entityId].attributes.attribution,
  };
}
