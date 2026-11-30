import { useState } from "react";
import { glyph, sources } from "../lib/reactions";

/** An animated Noto emoji: your downloaded file, then Google's CDN, then the plain emoji character. */
export default function Emoji({ code, size = 40 }) {
  const [attempt, setAttempt] = useState(0);
  const list = sources(code);
  return attempt < list.length ? (
    <img className="emoji" src={list[attempt]} alt="" width={size} height={size} onError={() => setAttempt(attempt + 1)} draggable="false" />
  ) : (
    <span className="emoji glyph" style={{ fontSize: size * 0.85 }}>{glyph(code)}</span>
  );
}
