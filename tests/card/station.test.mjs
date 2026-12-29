import assert from 'node:assert/strict';
import test from 'node:test';

import {
  deviceOfEntity,
  readStation,
  stageOf,
  stationDevices,
} from '../../custom_components/water_levels/card/data/station.js';
import { DEVICE, entity, fakeHass, READ_AT, state } from './fake-home-assistant.mjs';

test('a station has its level, trend and flood levels, highest first', () => {
  const station = readStation(fakeHass(), DEVICE);
  assert.equal(station.name, 'Mill Bridge');
  assert.equal(station.water.value, 0.862);
  assert.equal(station.water.decimals, 2);
  assert.equal(station.water.reportedAt, Date.parse(READ_AT));
  assert.equal(station.trend, 'rising');
  assert.equal(station.stage, 'normal');
  assert.equal(station.typical, 0.62);
  assert.deepEqual(station.levels.map((level) => level.name), ['serious', 'alert', 'watch']);
});

test('levels follow the unit chosen for the water level', () => {
  const station = readStation(fakeHass({ level: '86.2', unit: 'cm' }), DEVICE);
  assert.deepEqual(station.levels.map((level) => Math.round(level.value)), [230, 180, 140]);
  assert.equal(Math.round(station.typical), 62);
  assert.equal(station.stage, 'normal');
});

test('the lowest flood level is Watch, whichever number holds it', () => {
  const hass = fakeHass({ level: '1.0' });
  hass.states['number.mill_serious'].state = '0.9';
  const { levels, stage } = readStation(hass, DEVICE);
  assert.deepEqual(levels.map((l) => [l.name, l.value]), [['serious', 1.8], ['alert', 1.4], ['watch', 0.9]]);
  assert.equal(stage, 'watch');
});

test('a river at its low level is low, and a flood level wins over it', () => {
  const levels = [{ name: 'watch', value: 1 }, { name: 'low', value: 0.4 }];
  assert.equal(stageOf(levels, 0.4), 'low');
  assert.equal(stageOf(levels, 0.41), 'normal');
  assert.equal(stageOf(levels, 1), 'watch');
  assert.equal(stageOf(levels, undefined), 'normal');
});

test('where a source gives only a rate, the trend comes from it', () => {
  const trendAt = (rate) => {
    const id = 'sensor.mill_trend';
    const extra = [[entity(id, 'water_level_trend'), state(id, rate, { unit_of_measurement: 'm/h' })]];
    return readStation(fakeHass({ attributes: { trend: undefined }, extra }), DEVICE).trend;
  };
  assert.deepEqual([0.05, 0.01, -0.05, 'unknown'].map(trendAt), ['rising', 'steady', 'falling', undefined]);
});

test('a gauge that publishes only its flow shows the flow, with no levels', () => {
  const id = 'sensor.mill_discharge';
  const hass = fakeHass({ extra: [[entity(id, 'discharge'), state(id, 112.04, { unit_of_measurement: 'm³/s' })]] });
  assert.equal(readStation(hass, DEVICE).flow.value, 112.04);
  const { 'sensor.mill_water_level': level, ...withoutLevel } = hass.entities;
  hass.entities = withoutLevel;
  const station = readStation(hass, DEVICE);
  assert.equal(station.isLevel, false);
  assert.equal(station.water.decimals, 0);
  assert.deepEqual(station.levels, []);
});

test('an unavailable level has no value', () => {
  assert.equal(readStation(fakeHass({ level: 'unavailable' }), DEVICE).water.value, undefined);
});

test('without a position of its own, a station has that of the home', () => {
  const hass = fakeHass({ attributes: { latitude: undefined } });
  assert.equal(readStation(hass, DEVICE).latitude, 10);
});

test('only devices with water are stations', () => {
  const hass = fakeHass();
  hass.devices.country = { name: 'Ireland' };
  hass.entities['sensor.other'] = { entity_id: 'sensor.other', device_id: 'x', platform: 'sun' };
  assert.deepEqual(stationDevices(hass), [DEVICE]);
  assert.equal(deviceOfEntity(hass, 'number.mill_watch'), DEVICE);
  assert.equal(deviceOfEntity(hass, 'sensor.other'), undefined);
  assert.equal(readStation(hass, 'country'), undefined);
  assert.equal(readStation(hass, 'gone'), undefined);
});

test('the entities of a home are looked through once, until Home Assistant gives a new list', () => {
  const hass = fakeHass();
  let looks = 0;
  const counted = (entities) =>
    new Proxy(entities, {
      ownKeys(target) {
        looks += 1;
        return Reflect.ownKeys(target);
      },
    });
  hass.entities = counted(hass.entities);
  // A state that changes gives a new hass with the same list of entities
  for (let i = 0; i < 5; i += 1) readStation({ ...hass, states: { ...hass.states } }, DEVICE);
  assert.deepEqual(stationDevices(hass), [DEVICE]);
  assert.equal(looks, 1);

  const added = { ...entity('sensor.weir_level', 'water_level'), device_id: 'weir' };
  hass.entities = counted({ ...hass.entities, [added.entity_id]: added });
  hass.devices.weir = { name: 'Weir' };
  assert.deepEqual(stationDevices(hass), [DEVICE, 'weir']);
});
