import { YARD } from "../../lib/layout";

/** The outline loader around a yard: green while the turn runs down, red while a dropped player is given time to return.
 *  It advances in steps (about four a second) so it costs a few repaints instead of sixty. */
export default function TimerRing({ timer }) {
  const [x, y] = YARD[timer.seat];
  return (
    // the translate sits on a wrapper: the ring's own CSS transform (the rotation) would otherwise replace it
    <g transform={`translate(${x} ${y})`}>
      <circle
        className={`ring ${timer.kind}`}
        r="22.7"
        cy=".6"
        fill="none"
        pathLength="100"
        style={{ "--from": (100 * timer.left) / timer.total, animationDuration: `${timer.left}s`, animationDelay: `${timer.delay ?? 0}s`, animationTimingFunction: `steps(${Math.max(1, Math.round(timer.left * 4))})` }}
      />
    </g>
  );
}
