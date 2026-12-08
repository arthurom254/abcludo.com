import { useEffect, useState } from "react";

// Put the Noto animated emoji you want in public/reactions/<code>.webp and list the codes in
// public/reactions/manifest.json. A missing file falls back to Google's CDN, then to the plain emoji.
const FALLBACK = ["1f600", "1f602", "1f60e", "1f621", "1f62d", "1f44d", "1f389", "1f525", "1f631", "1f914", "1f64f", "1f4af"];

export const glyph = (code) => String.fromCodePoint(...code.split("-").map((h) => parseInt(h, 16)));
export const sources = (code) => [`${import.meta.env.BASE_URL}reactions/${code}.webp`, `https://fonts.gstatic.com/s/e/notoemoji/latest/${code}/512.webp`];

let list; // the manifest, once loaded
const resolved = new Map(); // code -> the url that loaded, or null when only the plain emoji is available
const keep = []; // decoded images are held in memory so opening the picker shows them at once

/** Load the list and decode every emoji at start-up, so the picker and the reactions never wait on the network. */
export async function preloadReactions() {
  const codes = await fetch(`${import.meta.env.BASE_URL}reactions/manifest.json`).then((r) => (r.ok ? r.json() : FALLBACK)).catch(() => FALLBACK);
  list = Array.isArray(codes) && codes.length ? codes : FALLBACK;
  await Promise.all(list.map(async (code) => {
    for (const src of sources(code)) {
      const img = new Image();
      img.src = src;
      try {
        await img.decode();
        keep.push(img);
        return resolved.set(code, src);
      } catch {
        /* try the next source */
      }
    }
    resolved.set(code, null);
  }));
}

/** The url to show for a code: known after preloading (null means use the plain emoji), undefined if not yet known. */
export const known = (code) => resolved.get(code);

export function useReactionList() {
  const [codes, setCodes] = useState(list ?? FALLBACK);
  useEffect(() => void (list && setCodes(list)), []);
  return codes;
}
