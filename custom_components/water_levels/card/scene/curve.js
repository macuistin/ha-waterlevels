/** A smooth line through points. */

const rounded = (value) => Number(value.toFixed(1));

/** An SVG path through each [x, y], with no corners. */
export function smoothPath(points) {
  const [first] = points;
  const parts = points.slice(1).map((end, i) => {
    const start = points[i];
    const before = points[i - 1] ?? start;
    const after = points[i + 2] ?? end;
    const leaving = [start[0] + (end[0] - before[0]) / 6, start[1] + (end[1] - before[1]) / 6];
    const arriving = [end[0] - (after[0] - start[0]) / 6, end[1] - (after[1] - start[1]) / 6];
    return `C${[...leaving, ...arriving, ...end].map(rounded).join(' ')}`;
  });
  return `M${first.map(rounded).join(' ')}${parts.join('')}`;
}
