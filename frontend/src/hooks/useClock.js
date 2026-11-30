import { useEffect, useState } from "react";

/** Counts locally between server snapshots (the server resyncs it about every second). Frozen while paused. */
export function useClock(state) {
  const [now, setNow] = useState(Date.now());
  const [stamp, setStamp] = useState(Date.now());
  useEffect(() => setStamp(Date.now()), [state.played, state.left]);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, []);
  const running = state.status === "playing" && !state.paused;
  const delta = running ? Math.max(0, (now - stamp) / 1000) : 0;
  return { elapsed: state.played + delta, left: state.left === null ? null : Math.max(0, state.left - delta) };
}

export const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
