import { useEffect, useRef, useState } from "react";
import { INK } from "../lib/layout";
import Icon from "./Icon";

const QUICK = ["Hi 👋", "Good luck", "Nice move!", "Oops", "Thanks", "Hurry up", "Well played", "Haha", "Wait for me", "Sorry", "One more?", "Brb"];
const clock = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** Room chat in a WhatsApp-style flow: mine on the right in green, others on the left in white. Bots never chat. */
export default function ChatPanel({ state, chat, typing, send, onClose }) {
  const [text, setText] = useState("");
  const [to, setTo] = useState(null); // null = everyone, otherwise a player index
  const end = useRef(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [chat.length]);
  const others = state.players.map((p, i) => ({ ...p, i })).filter((p) => p.i !== state.you && !p.away);
  const say = (t) => {
    if (t.trim()) send({ type: "chat", text: t, to: to === null ? null : [to] });
    setText("");
  };
  const typers = Object.entries(typing).filter(([i, until]) => until > Date.now() && +i !== state.you).map(([i]) => state.players[i]?.name);

  return (
    <aside className="panel chat">
      <header>
        <b>Chat</b>
        <button className="plain" onClick={onClose} aria-label="Close chat">✕</button>
      </header>
      <ol className="log">
        {chat.map((m, i) => {
          const mine = m.from === state.you;
          const first = i === 0 || chat[i - 1].from !== m.from;
          return (
            <li key={m.id} className={`msg${mine ? " mine" : ""}${first ? " first" : ""}`}>
              <div className="bub">
                {first && !mine && <b style={{ color: INK[state.players[m.from]?.seat ?? 0] }}>{state.players[m.from]?.name}</b>}
                {m.to && <em>{mine ? `to ${m.to.map((j) => state.players[j]?.name).filter((n, k) => m.to[k] !== state.you).join(", ")}` : "to you"}</em>}
                <span>{m.text}</span>
                <time>{clock(m.ts)}</time>
              </div>
            </li>
          );
        })}
        <li ref={end} className="typing">{typers.length ? `${typers.join(", ")} typing` : ""}{typers.length ? <i className="dots"><b /><b /><b /></i> : null}</li>
      </ol>
      <div className="chips">
        <button className={to === null ? "chip on" : "chip"} onClick={() => setTo(null)}>Everyone</button>
        {others.map((p) => (
          <button key={p.i} className={to === p.i ? "chip on" : "chip"} onClick={() => setTo(p.i)}>{p.name}</button>
        ))}
      </div>
      <div className="chips quick">
        {QUICK.map((q) => (
          <button key={q} className="chip" onClick={() => say(q)}>{q}</button>
        ))}
      </div>
      <form className="compose" onSubmit={(e) => (e.preventDefault(), say(text))}>
        <input value={text} maxLength={120} placeholder="Message" onChange={(e) => (setText(e.target.value), send({ type: "typing", to: to === null ? null : [to] }))} />
        <button className="round small send" aria-label="Send"><Icon name="send" size={18} /></button>
      </form>
    </aside>
  );
}
