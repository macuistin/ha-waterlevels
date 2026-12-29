/** A station as it was at a moment of the last day, from what Home Assistant recorded. */

/** The value a sensor had then: a state is recorded only when it changes, so the last one holds. */
export function valueThen(points, time) {
  return points?.findLast((point) => point.time <= time)?.value;
}

/** The station at `moment`. Its trend and the age of its reading are of now, so they are left out. */
export function stationThen(station, moment, recorded) {
  const then = (sensor) =>
    sensor && { ...sensor, value: valueThen(recorded[sensor.entityId], moment.time) };
  return {
    ...station,
    water: { ...station.water, value: moment.value, stale: false, reportedAt: undefined },
    stage: moment.stage,
    trend: undefined,
    temperature: then(station.temperature),
    flow: then(station.flow),
  };
}
