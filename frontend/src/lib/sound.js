import { getSettings } from "./settings";

let ctx;
const tone = (freq, start, length, type = "sine", gain = 0.12, slide = 0) => {
  ctx ??= new (window.AudioContext || window.webkitAudioContext)();
  const t = ctx.currentTime + start;
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  if (slide) osc.frequency.exponentialRampToValueAtTime(Math.max(40, freq + slide), t + length);
  amp.gain.setValueAtTime(gain, t);
  amp.gain.exponentialRampToValueAtTime(0.0001, t + length);
  osc.connect(amp).connect(ctx.destination);
  osc.start(t);
  osc.stop(t + length);
};

const SOUNDS = {
  turn: () => [660, 880].forEach((f, i) => tone(f, i * 0.12, 0.25, "triangle")),
  roll: () => [0, 1, 2, 3, 4].forEach((i) => tone(180 + Math.random() * 120, i * 0.07, 0.05, "square", 0.05)),
  tick: () => tone(300 + Math.random() * 200, 0, 0.04, "square", 0.04),
  move: () => tone(420, 0, 0.07, "sine", 0.1, 120),
  cut: () => [0, 1, 2].forEach((i) => tone(520 - i * 120, i * 0.12, 0.2, "sawtooth", 0.09, -150)),
  star: () => [1200, 1600, 2000].forEach((f, i) => tone(f, i * 0.06, 0.15, "sine", 0.05)),
  win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.14, 0.3, "triangle")),
};

/** Tiny synthesised sound effects, no audio files. Browsers need one tap on the page first. */
export const play = (name) => {
  if (!getSettings().sound) return;
  try {
    SOUNDS[name]?.();
  } catch {
    /* audio not available */
  }
};
