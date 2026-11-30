import { decode, encode } from "@msgpack/msgpack";

// Frames are binary msgpack, never JSON text. This hides the payload from a casual look in DevTools;
// it is not encryption, the real protection is that the server owns every rule and every roll.
export const pack = (message) => encode(message);
export const unpack = (buffer) => decode(new Uint8Array(buffer));
