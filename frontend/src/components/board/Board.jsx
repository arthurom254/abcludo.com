import { memo } from "react";
import Defs from "./Defs";
import Fields from "./Fields";
import Glyphs from "./Glyphs";
import Grid from "./Grid";
import TimerRing from "./TimerRing";

/** The painted board. It never changes, so it is drawn once and kept on its own layer. */
const BoardArt = memo(function BoardArt() {
  return (
    <svg className="board art" viewBox="0 0 150 150" role="img" aria-label="Ludo board">
      <Defs />
      <Fields />
      <Grid />
      <Glyphs />
    </svg>
  );
});

/** Static art underneath, a thin moving layer on top (timer rings and the pieces), so animation never repaints the paint. */
export default function Board({ children, timers = [] }) {
  return (
    <>
      <BoardArt />
      <svg className="board overlay" viewBox="0 0 150 150" aria-hidden="true">
        {timers.map((t) => (
          <TimerRing key={t.id} timer={t} />
        ))}
        {children}
      </svg>
    </>
  );
}
