import { useEffect, useState } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import Avatar from "../components/Avatar";
import Button from "../components/Button";
import PageTop from "../components/PageTop";
import { useAuth } from "../hooks/useAuth";
import { api } from "../lib/api";

export const Route = createFileRoute("/profile")({ component: Profile });

const pretty = (p) => `+${p.slice(0, 3)} ${p.slice(3, 6)} ${p.slice(6, 9)} ${p.slice(9)}`;

/** The only place coins are shown. Paying creates a pending request that an admin approves once the payment is confirmed. */
function Profile() {
  const { user, refresh, logout } = useAuth();
  const navigate = useNavigate();
  const [requests, setRequests] = useState([]);
  const [coins, setCoins] = useState("10");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  useEffect(() => void (refresh(), api("buy").then((d) => setRequests(d.requests))), [refresh]);
  if (!user) return null;
  const pay = (e) => {
    e.preventDefault();
    setError("");
    api("buy", { coins: Number(coins) })
      .then((d) => (setRequests(d.requests), setDone(true)))
      .catch((err) => setError(err.message));
  };
  return (
    <main className="page">
      <PageTop title="Profile" back="/" />
      <section className="card center">
        <Avatar name={user.nickname} size={84} />
        <h2>{user.nickname}</h2>
        <p className="coins"><strong>{user.coins}</strong> coins</p>
      </section>
      <form className="card form" onSubmit={pay}>
        <h2>Add coins</h2>
        <label>Phone number<input value={pretty(user.phone)} readOnly /></label>
        <label>Coins<input inputMode="numeric" value={coins} onChange={(e) => (setDone(false), setCoins(e.target.value.replace(/\D/g, "")))} /></label>
        {error && <p className="error" role="alert">{error}</p>}
        {done && <p className="ok" role="status">Payment started. Your coins are added once it is confirmed.</p>}
        <Button>Initiate payment</Button>
      </form>
      {requests.length > 0 && (
        <section className="card">
          <h2>Payments</h2>
          <ul className="history">
            {requests.map((r) => (
              <li key={r.id}><span>{r.coins} coins</span><em className={r.status}>{r.status}</em></li>
            ))}
          </ul>
        </section>
      )}
      <Button variant="ghost" className="wide" onClick={() => logout().then(() => navigate({ to: "/auth" }))}>Sign out</Button>
    </main>
  );
}
