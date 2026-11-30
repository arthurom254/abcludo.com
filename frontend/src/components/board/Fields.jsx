import { HOME, PALETTE, START, TRACK } from "../../lib/layout";
import Paint from "./Paint";
import Yard from "./Yard";

const TRIANGLES = ["60,90 60,60 75,75", "60,60 90,60 75,75", "90,60 90,90 75,75", "90,90 60,90 75,75"];

/** Everything painted a colour. Path cells are flat; yards and the centre carry the brush lines. */
export default function Fields() {
  return (
    <>
      {PALETTE.map((_, seat) => (
        <Yard key={seat} seat={seat} />
      ))}
      {HOME.flatMap((column, seat) =>
        column.map(([r, c]) => <rect key={`h${seat}${r}${c}`} x={c * 10} y={r * 10} width="10" height="10" fill={PALETTE[seat]} />),
      )}
      {START.map((index, seat) => (
        <rect key={`s${seat}`} x={TRACK[index][1] * 10} y={TRACK[index][0] * 10} width="10" height="10" fill={PALETTE[seat]} />
      ))}
      {TRIANGLES.map((points, seat) => (
        <Paint key={seat} as="polygon" points={points} color={PALETTE[seat]} />
      ))}
    </>
  );
}
