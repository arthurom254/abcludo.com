import { useEffect, useState } from "react";

// Put the Noto animated emoji you want in public/reactions/<code>.webp and list the codes in
// public/reactions/manifest.json. A missing file falls back to Google's CDN, then to the plain emoji.
const FALLBACK = ["1f600", "1f602", "1f60e", "1f621", "1f62d", "1f44d", "1f389", "1f525", "1f631", "1f914", "1f64f", "1f4af"];

export const glyph = (code) => String.fromCodePoint(...code.split("-").map((h) => parseInt(h, 16)));
export const sources = (code) => [`/reactions/${code}.webp`, `https://fonts.gstatic.com/s/e/notoemoji/latest/${code}/512.webp`];

let cache;
export function useReactionList() {
  const [list, setList] = useState(cache ?? FALLBACK);
  useEffect(() => {
    if (cache) return;
    fetch("/reactions/manifest.json")
      .then((r) => (r.ok ? r.json() : FALLBACK))
      .then((codes) => setList((cache = Array.isArray(codes) && codes.length ? codes : FALLBACK)))
      .catch(() => {});
  }, []);
  return list;
}
