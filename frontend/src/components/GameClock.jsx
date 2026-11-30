import { mmss, useClock } from "../hooks/useClock";

/** The running time (or the quick-match countdown). It ticks on its own so the table does not re-render with it. */
export default function GameClock({ state }) {
  const clock = useClock(state);
  const quick = state.left !== null;
  return <time className={quick && clock.left < 30 ? "low" : ""}>{quick ? mmss(clock.left) : mmss(clock.elapsed)}</time>;
}
