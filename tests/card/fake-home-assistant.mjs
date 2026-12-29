/** A `hass` object with one river station, as the dashboard hands it to a card. */

export const DEVICE = 'mill';
export const READ_AT = '2026-06-21T12:00:00+00:00';

const LEVEL = 'sensor.mill_water_level';

function entity(entity_id, translation_key, more = {}) {
  return { entity_id, translation_key, platform: 'water_levels', device_id: DEVICE, ...more };
}

function state(entity_id, value, attributes = {}) {
  return { entity_id, state: String(value), attributes };
}

export function fakeHass({ level = '0.862', unit = 'm', attributes = {}, extra = [] } = {}) {
  const pairs = [
    [
      entity(LEVEL, 'water_level', { display_precision: 3 }),
      state(LEVEL, level, {
        unit_of_measurement: unit,
        last_reported: READ_AT,
        stale: false,
        trend: 'rising',
        latitude: 53,
        longitude: -7,
        ...attributes,
      }),
    ],
    [entity('number.mill_watch', 'watch_level'), state('number.mill_watch', 1.4, { unit_of_measurement: 'm' })],
    [entity('number.mill_alert', 'alert_level'), state('number.mill_alert', 1.8, { unit_of_measurement: 'm' })],
    [entity('number.mill_serious', 'serious_level'), state('number.mill_serious', 2.3, { unit_of_measurement: 'm' })],
    [entity('number.mill_low', 'low_water_level'), state('number.mill_low', 'unknown', { unit_of_measurement: 'm' })],
    [entity('sensor.mill_stage', 'flood_stage'), state('sensor.mill_stage', 'normal', { typical_level_m: 0.62 })],
    ...extra,
  ];
  return {
    locale: { language: 'en', number_format: 'language', time_format: '24' },
    config: { latitude: 10, longitude: 20, time_zone: 'UTC' },
    devices: {
      [DEVICE]: { name: 'Mill Bridge', manufacturer: 'OPW', configuration_url: 'https://example.org/mill' },
    },
    formatEntityState: ({ state: now, attributes: { unit_of_measurement: unitShown } }, value = now) => `${value} ${unitShown}`,
    entities: Object.fromEntries(pairs.map(([entry]) => [entry.entity_id, entry])),
    states: Object.fromEntries(pairs.map(([, value]) => [value.entity_id, value])),
  };
}

export { entity, state };
