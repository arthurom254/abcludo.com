import { useEffect, useMemo, useRef, useState } from "react";
import { useMotion } from "../../hooks/useMotion";
import { PALETTE, isSafePos, spot, stack } from "../../lib/layout";
import { play } from "../../lib/sound";
import Piece from "./Piece";
import Sparkle from "./Sparkle";

const onStep = () => play("move");
const onCut = () => play("cut");

/** All pieces. `pieces[p][i]` belongs to `players[p]`. Shared spots are fanned out; arrivals on safe cells and home sparkle. */
export default function Pieces({ pieces, players, turn = -1, legal = [], onPick }) {
  const key = pieces.flat().join(","); // snapshots arrive as new arrays every second; only real changes should restart the motion
  const target = useMemo(() => key.split(",").map(Number), [key]);
  const { shown, returning } = useMotion(target, { onStep, onCut });
  const spots = shown.map((pos, n) => spot(players[n >> 2].seat, pos, n & 3));
  const [sparks, setSparks] = useState([]);
  const before = useRef(shown);

  useEffect(() => {
    const fresh = shown.flatMap((pos, n) => {
      const arrived = pos !== before.current[n] && pos === target[n] && pos >= 0 && isSafePos(players[n >> 2].seat, pos);
      return arrived ? [{ id: `${n}-${pos}-${Date.now()}`, at: spot(players[n >> 2].seat, pos, n & 3) }] : [];
    });
    before.current = shown;
    if (!fresh.length) return;
    play("star");
    setSparks((s) => [...s, ...fresh]);
    setTimeout(() => setSparks((s) => s.filter((x) => !fresh.includes(x))), 1100);
  }, [shown, target, players]);

  return (
    <>
      {shown.map((pos, n) => {
        const seat = players[n >> 2].seat;
        const mates = spots.flatMap((s, m) => (s.join() === spots[n].join() ? [m] : []));
        const { dx, dy, s } = stack(seat, pos, mates.indexOf(n), mates.length);
        return (
          <Piece key={n} x={spots[n][0] + dx} y={spots[n][1] + dy} s={s} color={PALETTE[seat]} returning={returning.includes(n)}
            active={n >> 2 === turn && legal.includes(n & 3)} onClick={() => onPick?.(n & 3)} />
        );
      })}
      {sparks.map((s) => (
        <Sparkle key={s.id} x={s.at[0]} y={s.at[1]} />
      ))}
    </>
  );
}
