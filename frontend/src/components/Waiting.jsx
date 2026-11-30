import { useState } from "react";
import Button from "./Button";
import Lineup from "./Lineup";
import Logo from "./Logo";

/** The room shown until it is full. A private room shows its code and a share link. */
export default function Waiting({ state, send }) {
  const [copied, setCopied] = useState(false);
  const link = `${location.origin}/join/${state.code}`;
  const text = `Join my Ludo game! Code ${state.code}: ${link}`;
  const copy = () => navigator.clipboard?.writeText(link).then(() => (setCopied(true), setTimeout(() => setCopied(false), 1500)));
  return (
    <main className="page">
      <header className="top">
        <button className="plain" onClick={() => send({ type: "leave" })}>‹ Leave</button>
        <h1><Logo />{state.mode === "quick" && <small className="tag">Quick</small>}</h1>
      </header>
      <section className="card center">
        <p className="hint">{state.count !== null ? "Starting match, please wait!.." : state.code ? `Waiting for your friends (${state.players.length}/${state.size})` : `Waiting for players (${state.players.length}/${state.size})`}</p>
        <Lineup size={state.size} players={state.players} />
        {state.count !== null && <p className="count">Kick-off in {Math.ceil(state.count)}…</p>}
        {state.code && (
          <div className="share">
            <span>Room code</span>
            <strong>{state.code}</strong>
            <a className="btn solid" href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noreferrer">Share on WhatsApp</a>
            {navigator.share && <Button variant="ghost" onClick={() => navigator.share({ title: "Ludo challenge", text, url: link }).catch(() => {})}>Share…</Button>}
            <Button variant="ghost" onClick={copy}>{copied ? "Link copied" : "Copy invite link"}</Button>
          </div>
        )}
      </section>
    </main>
  );
}
