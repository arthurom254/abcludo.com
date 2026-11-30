import { SAFE, START } from "./layout";

/** What a player's own browser bot cares about. Weights are editable and exportable as JSON. */
export const RULE_INFO = {
  capture: "Capture an opponent",
  home: "Reach home",
  homeColumn: "Enter the home column",
  leaveYard: "Bring a piece out of the yard",
  safe: "Land on a safe star",
  escape: "Move a piece that is in danger",
  danger: "Land where an opponent can hit me",
  leader: "Advance my front piece",
  rear: "Advance my rear piece",
};
export const DEFAULT_RULES = [
  { id: "capture", weight: 100 }, { id: "home", weight: 90 }, { id: "leaveYard", weight: 70 }, { id: "homeColumn", weight: 50 },
  { id: "escape", weight: 45 }, { id: "safe", weight: 40 }, { id: "danger", weight: -60 }, { id: "leader", weight: 15 }, { id: "rear", weight: 0 },
];

const cell = (seat, pos) => (START[seat] + pos) % 52;
const threatened = (state, seat, loopCell) =>
  state.pieces.some((row, p) => state.players[p].seat !== seat && row.some((x) => x >= 0 && x <= 50 && ((loopCell - cell(state.players[p].seat, x) + 52) % 52) <= 6 && ((loopCell - cell(state.players[p].seat, x) + 52) % 52) >= 1));

/** Scores every legal piece with the user's weights and returns the best one. Runs in the browser only. */
export function choose(state, rules) {
  const weight = Object.fromEntries(rules.map((r) => [r.id, Number(r.weight) || 0]));
  const me = state.players[state.you].seat;
  const mine = state.pieces[state.you];
  const front = Math.max(...mine);
  const rear = Math.min(...mine.filter((x) => x >= 0), 99);
  const scored = state.legal.map((i) => {
    const pos = mine[i];
    const dest = pos < 0 ? 0 : pos + state.dice;
    const onLoop = dest <= 50;
    const land = onLoop ? cell(me, dest) : -1;
    const hits = onLoop && !SAFE.has(land) && state.pieces.some((row, p) => p !== state.you && row.some((x) => x >= 0 && x <= 50 && cell(state.players[p].seat, x) === land));
    const features = {
      capture: hits, home: dest === 56, homeColumn: dest > 50 && dest < 56, leaveYard: pos < 0,
      safe: onLoop && SAFE.has(land), escape: pos >= 0 && pos <= 50 && !SAFE.has(cell(me, pos)) && threatened(state, me, cell(me, pos)),
      danger: onLoop && !SAFE.has(land) && !hits && threatened(state, me, land), leader: pos === front, rear: pos === rear,
    };
    const score = Object.entries(features).reduce((sum, [id, on]) => sum + (on ? weight[id] ?? 0 : 0), 0);
    return { i, score: score + pos / 1000 };
  });
  return scored.sort((a, b) => b.score - a.score)[0].i;
}
