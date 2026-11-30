import { HOME, TRACK } from "../../lib/layout";

const QUARTERS = [[0, 0], [90, 0], [0, 90], [90, 90]];

/** Thin engraved lines: every path cell, the four corner squares, the centre and the board edge. */
export default function Grid() {
  return (
    <g fill="none" stroke="#6b4a1f" strokeWidth=".4">
      <rect width="150" height="150" />
      {[...TRACK, ...HOME.flat()].map(([r, c]) => (
        <rect key={`${r}-${c}`} x={c * 10} y={r * 10} width="10" height="10" />
      ))}
      {QUARTERS.map(([x, y]) => (
        <rect key={`${x}-${y}`} x={x} y={y} width="60" height="60" />
      ))}
      <rect x="60" y="60" width="30" height="30" />
      <path d="M60 60L90 90M90 60L60 90" />
    </g>
  );
}
