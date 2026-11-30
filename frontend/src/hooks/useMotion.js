import { useEffect, useState } from "react";

/**
 * Walks displayed piece positions towards the server's, one cell at a time.
 * A captured piece stays where it was until every mover has settled, then flies home slowly (`returning`).
 */
export function useMotion(target, { step = 130, flight = 2600, onStep, onCut } = {}) {
  const [shown, setShown] = useState(target);
  const [returning, setReturning] = useState([]);

  useEffect(() => {
    const moving = shown.some((v, i) => v >= 0 && target[i] >= 0 && v !== target[i]);
    const victims = shown.flatMap((v, i) => (v >= 0 && target[i] < 0 ? [i] : []));
    if (!moving && !victims.length && shown.every((v, i) => v === target[i])) return;
    const behind = Math.max(0, ...target.map((t, i) => t - shown[i]));
    const timer = setTimeout(() => {
      if (!moving && victims.length) {
        setShown(shown.map((v, i) => (victims.includes(i) ? -1 : v)));
        setReturning(victims);
        onCut?.();
        setTimeout(() => setReturning([]), flight);
      } else {
        const next = shown.map((v, i) => (target[i] < 0 && v >= 0 ? v : v < 0 || target[i] < v ? target[i] : v < target[i] ? v + 1 : v));
        if (next.some((v, i) => v !== shown[i] && v >= 0)) onStep?.();
        setShown(next);
      }
    }, behind > 6 ? 30 : step);
    return () => clearTimeout(timer);
  }, [shown, target, step, flight, onStep, onCut]);

  return { shown, returning };
}
