import { useState } from "react";
import { glyph, known, sources } from "../lib/reactions";

/** An animated Noto emoji. After preloading it uses the source that is known to work, so nothing flashes or waits. */
export default function Emoji({ code, size = 40 }) {
  const [attempt, setAttempt] = useState(0);
  const url = known(code);
  const src = url === undefined ? sources(code)[attempt] : url ?? undefined;
  return src ? (
    <img className="emoji" src={src} alt="" width={size} height={size} onError={() => (url === undefined ? setAttempt(attempt + 1) : setAttempt(99))} draggable="false" />
  ) : (
    <span className="emoji glyph" style={{ fontSize: size * 0.85 }}>{glyph(code)}</span>
  );
}
