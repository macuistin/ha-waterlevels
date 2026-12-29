/** The sizes offered for a river card, in columns and rows of Home Assistant's grid. */

/** In pixels, and the space between two rows. */
const ROW = 56;
const ROW_GAP = 8;

/** Twelve columns are the whole width of a section, and `full` is that of a section of any width. */
const COLUMNS = 12;

export const SIZES = [
  { name: 'mini', columns: 3, rows: 1 },
  { name: 'square', columns: 3, rows: 2 },
  { name: 'line', columns: COLUMNS, rows: 1 },
  { name: 'strip', columns: COLUMNS, rows: 2 },
  { name: 'small', columns: 6, rows: 4 },
  { name: 'standard', columns: COLUMNS, rows: 4 },
  { name: 'tall', columns: 6, rows: 7 },
  { name: 'large', columns: COLUMNS, rows: 8 },
  { name: 'wall', columns: 'full', rows: 10 },
];

export const DEFAULT_SIZE = { columns: COLUMNS, rows: 4 };
export const LEAST_SIZE = { min_columns: 3, min_rows: 1 };

/** The height of that many rows, or undefined where a dashboard doesn't say how many. */
export function heightOfRows(rows) {
  return Number.isInteger(rows) && rows > 0 ? rows * ROW + (rows - 1) * ROW_GAP : undefined;
}

/** The offered size that a card has, or undefined for one of the user's own. */
export function sizeOfCard({ grid_options: chosen } = {}) {
  const { columns, rows } = { ...DEFAULT_SIZE, ...chosen };
  return SIZES.find((size) => size.columns === columns && size.rows === rows)?.name;
}

export const columnsOf = ({ columns }) => (columns === 'full' ? COLUMNS : columns);
