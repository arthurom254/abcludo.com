import { useCallback, useEffect, useRef, useState } from "react";
import { pack, unpack } from "../lib/codec";

/** One authenticated binary websocket. Exposes the latest match state plus chat, typing and reaction events. */
export function useSocket(user) {
  const [state, setState] = useState(null);
  const [ready, setReady] = useState(false);
  const [answered, setAnswered] = useState(false); // the server has said yes or no to "do I have a game?" at least once
  const [chat, setChat] = useState([]);
  const [typing, setTyping] = useState({});
  const [reactions, setReactions] = useState([]);
  const [error, setError] = useState("");
  const socket = useRef(null);
  const leaveTimer = useRef(0);
  const userId = user?.id;

  useEffect(() => {
    if (!userId) return;
    let closed = false;
    let timer;
    const connect = () => {
      const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/ludo/`);
      ws.binaryType = "arraybuffer";
      socket.current = ws;
      ws.onopen = () => ws.send(pack({ type: "resume" }));
      ws.onmessage = (e) => {
        const m = unpack(e.data);
        if (m.type === "state" || m.type === "idle") clearTimeout(leaveTimer.current);
        if (m.type === "state") (setState(m), setReady(true), setAnswered(true));
        else if (m.type === "idle") (setState(null), setChat([]), setReady(true), setAnswered(true));
        else if (m.type === "history") setChat(m.log);
        else if (m.type === "chat") setChat((c) => [...c.slice(-39), m]);
        else if (m.type === "error") setError(m.msg);
        else if (m.type === "typing") {
          setTyping((t) => ({ ...t, [m.from]: Date.now() + 3000 }));
          setTimeout(() => setTyping((t) => (t[m.from] <= Date.now() ? { ...t, [m.from]: 0 } : t)), 3100);
        } else if (m.type === "react") {
          const id = Math.random().toString(36).slice(2);
          setReactions((r) => [...r, { ...m, id }]);
          setTimeout(() => setReactions((r) => r.filter((x) => x.id !== id)), 3200);
        }
      };
      ws.onclose = (e) => {
        setReady(false);
        if (!closed && e.code !== 4401) timer = setTimeout(connect, 1000);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(timer);
      socket.current?.close();
      setState(null);
      setAnswered(false);
    };
  }, [userId]);

  const send = useCallback((msg) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(pack(msg));
  }, []);
  /** Leave the game. If the server does not answer in two seconds (a dead or stuck connection) go back to the lobby anyway
   *  and reconnect, which asks the server again what game, if any, this player is in. The button can never hang. */
  const leave = useCallback(() => {
    send({ type: "leave" });
    clearTimeout(leaveTimer.current);
    leaveTimer.current = setTimeout(() => {
      setState(null);
      setChat([]);
      socket.current?.close();
    }, 2000);
  }, [send]);

  return { state, ready, answered, send, leave, chat, typing, reactions, error, clearError: () => setError("") };
}
