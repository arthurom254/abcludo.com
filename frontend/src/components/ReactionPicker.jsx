import { useState } from "react";
import { useReactionList } from "../lib/reactions";
import Avatar from "./Avatar";
import Emoji from "./Emoji";

/** One tap on an emoji sends it. Pick everyone (default) or a single player first. Reactions are not chat. */
export default function ReactionPicker({ state, send, onClose }) {
  const list = useReactionList();
  const [to, setTo] = useState("all");
  return (
    <aside className="panel react">
      <div className="chips">
        <button className={to === "all" ? "chip on" : "chip"} onClick={() => setTo("all")}>Everyone</button>
        {state.players.map((p, i) => i !== state.you && (
          <button key={i} className={to === i ? "chip on" : "chip"} onClick={() => setTo(i)}>
            <Avatar name={p.name} size={20} /> {p.name}
          </button>
        ))}
      </div>
      <div className="emojis">
        {list.map((code) => (
          <button key={code} className="plain" onClick={() => (send({ type: "react", code, to }), onClose())}>
            <Emoji code={code} size={42} />
          </button>
        ))}
      </div>
    </aside>
  );
}
