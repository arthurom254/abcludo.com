import { DARK } from "../../lib/layout";

/** A raised wooden ring marking a piece's spot in the yard. */
export default function Ring({ x, y, seat, color }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r="5.9" cx=".35" cy=".6" fill="#000" opacity=".3" />
      <circle r="5.8" fill="#e4bd88" stroke="#6b4a1f" strokeWidth=".45" />
      <circle r="3.9" fill={color} stroke={DARK[seat]} strokeWidth="1" />
    </g>
  );
}
