import { useEffect, useRef, useState } from "react";
import { useGame } from "../hooks/useGame";
import { useReadyAfter } from "../hooks/useReadyAfter";
import { choose } from "../lib/autopilot";
import { play } from "../lib/sound";
import { update, useSettings } from "../lib/settings";
import AutopilotModal from "./AutopilotModal";
import Board from "./board/Board";
import Pieces from "./board/Pieces";
import ChatPanel from "./ChatPanel";
import GameClock from "./GameClock";
import ReactionPicker from "./ReactionPicker";
import SeatOverlay from "./SeatOverlay";
import StatsModal from "./StatsModal";
import TableDice from "./TableDice";
import TopBar from "./TopBar";
import WinnerModal from "./WinnerModal";

/** The match: just the board, the players around it, the dice on the table and a few round buttons. */
export default function Table({ state, send, onLeave, onAgain }) {
  const { chat, typing, reactions, ready: online } = useGame();
  const settings = useSettings();
  const scene = useRef(null);
  const board = useRef(null);
  const dice = useRef(null);
  const latest = useRef(state);
  latest.current = state;
  const [panel, setPanel] = useState(null);
  const [settled, setSettled] = useState(state.rolls);
  const [bubbles, setBubbles] = useState({});
  const [seen, setSeen] = useState(chat.length);
  const playing = state.status === "playing";
  const mine = state.turn === state.you;
  const ready = useReadyAfter(state.wait, `${state.turn}-${state.rolls}-${state.phase}`);
  const who = state.players[state.turn];

  useEffect(() => void (mine && playing && state.phase === "roll" && play("turn")), [mine, playing, state.phase, state.turn]);
  useEffect(() => void (state.status === "over" && state.winners.includes(state.you) && play("win")), [state.status, state.winners, state.you]);
  useEffect(() => void (panel === "chat" && setSeen(chat.length)), [panel, chat.length]);

  useEffect(() => {
    const m = chat[chat.length - 1];
    if (!m) return;
    setBubbles((b) => ({ ...b, [m.from]: { id: m.id, text: m.text } }));
    const t = setTimeout(() => setBubbles((b) => (b[m.from]?.id === m.id ? { ...b, [m.from]: null } : b)), Math.min(6000, Math.max(3000, m.text.length * 90)));
    return () => clearTimeout(t);
  }, [chat.length]); // eslint-disable-line react-hooks/exhaustive-deps

  // my own bot: the rules live in this browser, so the tab has to stay open
  useEffect(() => {
    if (!settings.autopilot || !playing || state.paused || !mine) return;
    if (state.phase === "roll") {
      const t = setTimeout(() => dice.current?.throw(), state.wait * 1000 + 600);
      return () => clearTimeout(t);
    }
    if (state.phase === "move" && state.legal.length) {
      const t = setTimeout(() => send({ type: "move", piece: choose(latest.current, settings.rules) }), 2000);
      return () => clearTimeout(t);
    }
  }, [settings.autopilot, playing, state.paused, mine, state.phase, state.rolls, state.turn]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const esc = (e) => e.key === "Escape" && setPanel(null);
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);

  const timers = state.players.flatMap((p, i) => [
    ...(p.drop !== null ? [{ seat: p.seat, kind: "drop", left: p.drop, total: state.grace, id: `drop-${p.seat}` }] : []),
    ...(playing && !state.paused && i === state.turn && !p.away && state.phase !== "pass"
      ? [{ seat: p.seat, kind: "turn", left: state.turn_left, total: state.turn_total, delay: state.wait, id: `turn-${state.turn}-${state.rolls}-${state.phase}` }]
      : []),
  ]);
  const headline = state.status === "over" ? "Game over" : state.paused ? "Waiting for players to reconnect…" : mine ? "Your turn now.." : `${who.name} turn now..`;
  const exit = () => (!playing || confirm("Leave the match? A bot takes your seat and your stake stays in the pot.")) && onLeave();

  return (
    <main className="scene" ref={scene}>
      <TopBar onExit={exit} sound={settings.sound} onSound={() => update({ sound: !settings.sound })} onStats={() => setPanel("stats")}
        onReact={() => setPanel(panel === "react" ? null : "react")} onChat={() => setPanel(panel === "chat" ? null : "chat")}
        unread={panel !== "chat" && chat.length > seen} bot={settings.autopilot} onBot={() => setPanel("bot")} />
      <div className="hud">
        <strong>{headline}</strong>
        {state.note && <span>{state.note}</span>}
        <GameClock state={state} />
      </div>
      <div className="boardwrap" ref={board}>
        <Board timers={timers}>
          <Pieces pieces={state.pieces} players={state.players} turn={mine && state.phase === "move" && settled === state.rolls ? state.you : -1}
            legal={state.legal} onPick={(piece) => send({ type: "move", piece })} />
        </Board>
        <SeatOverlay players={state.players} you={state.you} bubbles={bubbles} reactions={reactions} />
      </div>
      <TableDice ref={dice} sceneRef={scene} boardRef={board} value={state.dice} rolls={state.rolls} seat={who.seat}
        canThrow={mine && playing && !state.paused && state.phase === "roll" && ready} onThrow={() => send({ type: "roll" })} onSettled={setSettled} />
      {!online && <p className="away" role="status">Reconnecting…</p>}
      {(panel === "chat" || panel === "react") && <div className="backdrop" onClick={() => setPanel(null)} aria-hidden="true" />}
      {panel === "chat" && <ChatPanel state={state} chat={chat} typing={typing} send={send} onClose={() => setPanel(null)} />}
      {panel === "react" && <ReactionPicker state={state} send={send} onClose={() => setPanel(null)} />}
      {panel === "stats" && <StatsModal state={state} onClose={() => setPanel(null)} />}
      {panel === "bot" && <AutopilotModal onClose={() => setPanel(null)} />}
      {state.status === "over" && <WinnerModal state={state} onAgain={onAgain} onLeave={onLeave} />}
    </main>
  );
}
