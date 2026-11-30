import { useEffect, useState } from "react";

/** False for `seconds` after `key` changes. Gives the next player a beat before they can shake the dice. */
export function useReadyAfter(seconds, key) {
  const [ready, setReady] = useState(seconds <= 0);
  useEffect(() => {
    setReady(seconds <= 0);
    const t = setTimeout(() => setReady(true), seconds * 1000);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return ready;
}
