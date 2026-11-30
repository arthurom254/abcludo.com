// Board geometry. 15x15 grid drawn in a 150x150 viewBox (one cell = 10 units).
// Seats run clockwise: 0 green (top left), 1 red, 2 blue, 3 yellow. A piece is -1 in the yard,
// 0..50 on the 52-cell loop, 51..55 in the home column and 56 at home (same as the server).
export const PALETTE = ["#4d7d2b", "#d73a3c", "#0f4c96", "#fdeb00"];
export const INK = ["#1b6b12", "#8a1414", "#1a1ad0", "#e6cf00"];
export const DARK = ["#2f5a18", "#8f1f21", "#0a3166", "#b9a800"];
export const START = [0, 13, 26, 39];
export const SAFE_STARS = [8, 21, 34, 47];
export const SAFE = new Set([0, 8, 13, 21, 26, 34, 39, 47]);

const turnCell = ([r, c], k) => (k ? turnCell([c, 14 - r], k - 1) : [r, c]);
const turnXY = ([x, y], k) => (k ? turnXY([150 - y, x], k - 1) : [x, y]);
export const cellCentre = ([r, c]) => [c * 10 + 5, r * 10 + 5];

const quarter = [[6, 1], [6, 2], [6, 3], [6, 4], [6, 5], [5, 6], [4, 6], [3, 6], [2, 6], [1, 6], [0, 6], [0, 7], [0, 8]];
export const TRACK = Array.from({ length: 52 }, (_, i) => turnCell(quarter[i % 13], (i / 13) | 0));
export const HOME = [0, 1, 2, 3].map((k) => [1, 2, 3, 4, 5].map((n) => turnCell([7, n], k)));
export const YARD = [0, 1, 2, 3].map((k) => turnXY([30, 30], k));
export const SLOTS = [[0, -13.5], [-13.5, 0], [13.5, 0], [0, 13.5]];
const HOME_SPOT = [0, 1, 2, 3].map((k) => turnXY([65, 75], k));

/** Top left corner of each seat's 6x6 quarter. */
export const QUARTER = [[0, 0], [90, 0], [90, 90], [0, 90]];
/** Avatar sits in the quarter's corner nearest the centre; a reaction pops up on the opposite side, level with it. */
export const AVATAR = [[52, 52], [8, 52], [8, 8], [52, 8]].map(([x, y], s) => [QUARTER[s][0] + x, QUARTER[s][1] + y]);
export const REACT = [[15, 52], [45, 52], [45, 8], [15, 8]].map(([x, y], s) => [QUARTER[s][0] + x, QUARTER[s][1] + y]);
/** Name label: above the yard for the top seats, below for the bottom seats. */
export const LABEL = [0, 1, 2, 3].map((s) => [QUARTER[s][0] + 30, QUARTER[s][1] + (s < 2 ? 4.5 : 56)]);

/** Centre of a piece (x, y) for a seat, a position and its index. */
export const spot = (seat, pos, idx) =>
  pos < 0
    ? [YARD[seat][0] + SLOTS[idx][0], YARD[seat][1] + SLOTS[idx][1]]
    : pos <= 50
      ? cellCentre(TRACK[(START[seat] + pos) % 52])
      : pos <= 55
        ? cellCentre(HOME[seat][pos - 51])
        : HOME_SPOT[seat];

/** Safe landing: a star or start cell, the home column, or home. */
export const isSafePos = (seat, pos) => pos >= 51 || (pos >= 0 && SAFE.has((START[seat] + pos) % 52));

/** Offset and scale for the k-th of n pieces sharing a spot. */
export const stack = (seat, pos, k, n) => {
  const off = (k - (n - 1) / 2) * (pos === 56 ? 4 : 2.8);
  const vertical = pos === 56 && seat % 2 === 0;
  return { dx: vertical ? 0 : off, dy: vertical ? off : 0, s: pos === 56 ? 0.58 : n > 1 ? 0.78 : 1 };
};

/** Rectangles (board units) the dice must not come to rest on: the cross of path cells and the centre. */
export const TRACK_ZONES = [[60, 0, 30, 150], [0, 60, 150, 30]];
