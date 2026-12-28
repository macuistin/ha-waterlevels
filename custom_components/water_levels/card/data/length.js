/** Lengths in the unit a person chose for a sensor. */

const METRES_IN = {
  km: 1000,
  m: 1,
  cm: 0.01,
  mm: 0.001,
  mi: 1609.344,
  nmi: 1852,
  yd: 0.9144,
  ft: 0.3048,
  in: 0.0254,
};

/** A length in another unit. A unit we don't know is left as it is. */
export function convertLength(value, from, to) {
  if (from === to || !METRES_IN[from] || !METRES_IN[to]) return value;
  return (value * METRES_IN[from]) / METRES_IN[to];
}
