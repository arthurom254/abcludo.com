import { SAFE_STARS, START, TRACK, cellCentre } from "../../lib/layout";

const star = Array.from({ length: 10 }, (_, i) => {
  const a = (Math.PI / 5) * i - Math.PI / 2;
  const r = i % 2 ? 1.5 : 3.6;
  return `${(Math.cos(a) * r).toFixed(2)},${(Math.sin(a) * r).toFixed(2)}`;
}).join(" ");

/** Stars mark the safe cells; an arrow on each start cell points the way in. */
export default function Glyphs() {
  return (
    <>
      {SAFE_STARS.map((index) => {
        const [x, y] = cellCentre(TRACK[index]);
        return <polygon key={index} points={star} transform={`translate(${x} ${y})`} fill="#6b4a1f" fillOpacity=".7" />;
      })}
      {START.map((index, seat) => {
        const [x, y] = cellCentre(TRACK[index]);
        return (
          <path key={seat} d="M-3.2 0H3M.8-2.2L3 0L.8 2.2" transform={`translate(${x} ${y}) rotate(${seat * 90})`}
            fill="none" stroke="#1c0f06" strokeWidth=".7" strokeLinecap="round" strokeLinejoin="round" />
        );
      })}
    </>
  );
}
