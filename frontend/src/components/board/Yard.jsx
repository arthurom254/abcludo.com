import { PALETTE, SLOTS, YARD } from "../../lib/layout";
import Paint from "./Paint";
import Ring from "./Ring";

/** A coloured circle in a corner with four rings. Its timer outline lives in the moving layer (TimerRing). */
export default function Yard({ seat }) {
  const [x, y] = YARD[seat];
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r="22.7" cy=".6" fill="#000" opacity=".45" />
      <Paint as="circle" r="22" color={PALETTE[seat]} stroke="#6b4a1f" strokeWidth=".5" />
      {SLOTS.map(([dx, dy]) => (
        <Ring key={`${dx}${dy}`} x={dx} y={dy} seat={seat} color={PALETTE[seat]} />
      ))}
    </g>
  );
}
