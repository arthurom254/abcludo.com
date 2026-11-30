import { useEffect, useState } from "react";
import { Link, createFileRoute } from "@tanstack/react-router";
import Avatar from "../components/Avatar";
import Button from "../components/Button";
import Logo from "../components/Logo";
import MatchOptions, { toRequest } from "../components/MatchOptions";
import Tabs from "../components/Tabs";
import { useAuth } from "../hooks/useAuth";
import { useGame } from "../hooks/useGame";

export const Route = createFileRoute("/")({ component: Lobby });

function Lobby() {
  const { user } = useAuth();
  const { ready, send, error, clearError } = useGame();
  const [tab, setTab] = useState("online");
  const [code, setCode] = useState("");
  const [options, setOptions] = useState({ size: 2, stake: 0, mode: "classic", minutes: 5, stakeCustom: "", minutesCustom: "" });

  useEffect(() => {
    const pending = sessionStorage.getItem("join");
    if (ready && pending) (sessionStorage.removeItem("join"), setTab("friends"), send({ type: "code", code: pending }));
  }, [ready, send]);

  if (!user) return null;
  const go = (type, extra) => (clearError(), send({ type, ...extra }));
  return (
    <main className="page">
      <header className="top">
        <span />
        <h1><Logo /></h1>
        <Link to="/profile" className="me" aria-label="Profile">
          <Avatar name={user.nickname} size={34} />
        </Link>
      </header>
      <Tabs value={tab} onChange={(t) => (clearError(), setTab(t))} options={[{ value: "online", label: "Play online" }, { value: "friends", label: "Challenge friends" }]} />
      {tab === "online" ? (
        <section className="card form">
          <MatchOptions value={options} onChange={setOptions} coins={user.coins} />
          {error && <p className="error" role="alert">{error}</p>}
          <Button disabled={!ready} onClick={() => go("join", toRequest(options, false))}>Play</Button>
        </section>
      ) : (
        <>
          <section className="card form">
            <h2>Start a challenge</h2>
            <MatchOptions value={options} onChange={setOptions} coins={user.coins} friends />
            {error && <p className="error" role="alert">{error}</p>}
            <Button disabled={!ready} onClick={() => go("create", toRequest(options, true))}>Challenge friends</Button>
            <p className="hint">You get a code and a link to send on WhatsApp. The game starts when everyone has joined.</p>
          </section>
          <section className="card form">
            <h2>Got a code?</h2>
            <input value={code} maxLength={6} placeholder="ABC123" aria-label="Room code" onChange={(e) => setCode(e.target.value.toUpperCase())} />
            <Button variant="ghost" disabled={!ready || code.length < 6} onClick={() => go("code", { code })}>Join friend's game</Button>
          </section>
        </>
      )}
    </main>
  );
}
