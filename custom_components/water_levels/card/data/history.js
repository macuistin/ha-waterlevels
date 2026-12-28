/** What Home Assistant recorded of a sensor, evenly spaced for drawing. */

const HOUR = 3_600_000;
const KEPT_FOR = 5 * 60_000;

/** Requests by sensors and hours, so that cards showing the same station share one. */
const kept = new Map();

function pointsOf(states = []) {
  return states
    .map((state) => ({ time: (state.lu ?? state.lc) * 1000, value: Number.parseFloat(state.s) }))
    .filter((point) => Number.isFinite(point.value));
}

async function askForHistory(hass, entityIds, hours, now) {
  const answer = await hass.callWS({
    type: 'history/history_during_period',
    start_time: new Date(now - hours * HOUR).toISOString(),
    end_time: new Date(now).toISOString(),
    entity_ids: entityIds,
    minimal_response: true,
    no_attributes: true,
    significant_changes_only: false,
  });
  return Object.fromEntries(entityIds.map((id) => [id, pointsOf(answer[id])]));
}

/** The recorded points of some sensors, by entity id. */
export function readHistory(hass, entityIds, hours, now = Date.now()) {
  const key = `${hours}:${[...entityIds].sort().join()}`;
  const held = kept.get(key);
  if (held && now - held.askedAt < KEPT_FOR) return held.answer;
  const answer = askForHistory(hass, entityIds, hours, now);
  kept.set(key, { askedAt: now, answer });
  // A failed request is not kept, so the next drawing asks again
  answer.catch(() => kept.delete(key));
  return answer;
}

/** The hourly means of a sensor, which Home Assistant keeps for longer than its states. */
export async function readHourlyMeans(hass, entityId, hours, now = Date.now()) {
  const answer = await hass.callWS({
    type: 'recorder/statistics_during_period',
    start_time: new Date(now - hours * HOUR).toISOString(),
    statistic_ids: [entityId],
    period: 'hour',
    types: ['mean'],
  });
  return (answer[entityId] ?? [])
    .map(({ start, mean }) => ({ time: start, value: mean }))
    .filter((point) => Number.isFinite(point.value));
}

/**
 * The points as `count` values from `from` to `to`. A state is recorded only when it
 * changes, so a value holds until the next one. Before the first, the first holds.
 */
export function evenlySpaced(points, { from, to, count }) {
  if (!points.length) return [];
  let next = 0;
  return Array.from({ length: count }, (_, i) => {
    const time = from + ((to - from) * i) / (count - 1);
    while (next < points.length && points[next].time <= time) next += 1;
    return { time, value: points[Math.max(next - 1, 0)].value };
  });
}

/** The last hours of a sensor, evenly spaced and ending at the value it has now. */
export function recentSeries(points, current, { hours, count, now = Date.now() }) {
  const known = points?.length ? points : [{ time: now, value: current }];
  const series = evenlySpaced(known, { from: now - hours * HOUR, to: now, count });
  series[series.length - 1] = { time: now, value: current };
  return series;
}

/** The value part of the way through a series, where 0 is its start and 1 its end. */
export function valueAt(series, part) {
  const at = part * (series.length - 1);
  const [before, after] = [series[Math.floor(at)], series[Math.ceil(at)]];
  return before.value + (after.value - before.value) * (at % 1);
}
