import { useCallback, useEffect, useRef, useState } from "react";
import { Link, createFileRoute, useNavigate } from "@tanstack/react-router";
import "pesaqr";
import Avatar from "../components/Avatar";
import Button from "../components/Button";
import PageTop from "../components/PageTop";
import { useAuth } from "../hooks/useAuth";
import { api } from "../lib/api";
import { ksh, quote } from "../lib/fees";
import "../payment-modal.css";

export const Route = createFileRoute("/profile")({ component: Profile });
const OWNER_PHONE = "254796556108";
const pretty = (p) => `+${p.slice(0, 3)} ${p.slice(3, 6)} ${p.slice(6, 9)} ${p.slice(9)}`;

const local = (p) => (p ? `0${p.slice(3, 6)} ${p.slice(6, 9)} ${p.slice(9)}` : "—");
const localRaw = (p) => (p ? `0${p.slice(3)}` : "");

const CODE_RE = /^[A-Z0-9]{10}$/;
const cleanCode = (s) => s.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 10);

const Chevron = () => (
  <svg className="chev" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
    <path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const WITHDRAW_LABEL = { pending: "Awaiting payment", completed: "Paid", rejected: "Returned" };

function Row({ kind, r, onOpen }) {
  const label =
    kind === "deposit" && r.status === "pending"
      ? r.transactionId ? "Pending · code sent" : "Pending · tap to pay"
      : kind === "withdraw"
        ? `${WITHDRAW_LABEL[r.status] ?? r.status}${r.status !== "rejected" && r.payoutKes != null ? ` · ${ksh(r.payoutKes)}` : ""}`
        : r.status;
  const inner = (
    <>
      <span className="lead" aria-hidden="true">{kind === "deposit" ? "↓" : "↑"}</span>
      <span className="txt">
        <b>{r.coins} coins</b>
        <em className={r.status}>{label}</em>
      </span>
    </>
  );
  return onOpen ? (
    <button type="button" className="row-item" onClick={onOpen}>{inner}<Chevron /></button>
  ) : (
    <div className="row-item">{inner}</div>
  );
}

function ScaledQR({ size = 224, ...props }) {
  const ref = useRef(null);
  const [fit, setFit] = useState({ scale: 1, height: size });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => {
      const w = el.offsetWidth;
      const h = el.offsetHeight;
      if (w > 0) setFit({ scale: size / w, height: h * (size / w) });
    };
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    measure();
    return () => ro.disconnect();
  }, [size]);

  return (
    <div style={{ width: size, height: fit.height, overflow: "hidden" }}>
      <pesa-qr
        ref={ref}
        width={600}
        {...props}
        style={{ display: "inline-block", width: "max-content", transform: `scale(${fit.scale})`, transformOrigin: "top left" }}
      />
    </div>
  );
}

function PaymentModal({ request, onClose, onSubmitted }) {
  const { user } = useAuth();
  const kes = request.priceKes ?? request.coins; // what to send, in Ksh: the server prices the coins
  const [result, setResult] = useState(null);
  const [copied, setCopied] = useState("");
  const [code, setCode] = useState(request.transactionId || "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const copy = (label, text) =>
    navigator.clipboard
      ?.writeText(String(text))
      .then(() => {
        setCopied(label);
        setTimeout(() => setCopied(""), 1500);
      })
      .catch(() => {});

  const onPaste = (e) => {
    const text = e.clipboardData.getData("text");
    const found = text.toUpperCase().match(/\b[A-Z0-9]{10}\b/);
    if (found && text.length > 10) {
      e.preventDefault();
      setCode(found[0]);
      setError("");
    }
  };

  const submit = (e) => {
    e.preventDefault();
    if (!CODE_RE.test(code)) return setError("Enter the 10-character code from your M-Pesa SMS.");
    setError("");
    setBusy(true);
    api("buy/confirm", { id: request.id, transactionId: code })
      .then((d) => (onSubmitted(d), setResult(d.request), setSent(true)))
      .catch((err) => setError(err.message))
      .finally(() => setBusy(false));
  };

  return (
    <div className="modal" onClick={onClose}>
      <div
        className="sheet pay"
        role="dialog"
        aria-modal="true"
        aria-labelledby="pay-title"
        onClick={(e) => e.stopPropagation()}
      >
        {sent ? (
          <>
            <h2 id="pay-title">{result?.status === "completed" ? "Payment confirmed" : "Code received"}</h2>
            {result?.status === "completed" ? (
              <p>
                We received <strong>{ksh(kes)}</strong> (transaction <strong>{code}</strong>). <strong>{request.coins} coins</strong> have
                been added to your balance.
              </p>
            ) : (
              <p>
                We have transaction <strong>{code}</strong> for <strong>{request.coins} coins</strong>. They are added to your balance
                automatically as soon as the payment confirmation reaches us.
              </p>
            )}
            <Button className="wide" onClick={onClose}>Done</Button>
          </>
        ) : (
          <>
            <h2 id="pay-title">Complete your payment</h2>
            <p>
              Send <strong>{ksh(kes)}</strong> with M-Pesa for <strong>{request.coins} coins</strong>, then enter the transaction
              code from the confirmation SMS below.
            </p>

            <div className="pay-grid">
              <div className="qr">
                {OWNER_PHONE && (
                  <ScaledQR
                    key={kes}
                    type="phone"
                    phoneNumber={localRaw(OWNER_PHONE)}
                    amount={String(kes)}
                    size={224}
                  />
                )}
              </div>
              <dl className="pay-details">
                <div>
                  <dt>Send money to</dt>
                  <dd>
                    <span className="num">{local(OWNER_PHONE)}</span>
                    <button type="button" className="copy" onClick={() => copy("phone", localRaw(OWNER_PHONE))}>
                      {copied === "phone" ? "Copied" : "Copy"}
                    </button>
                  </dd>
                </div>
                <div>
                  <dt>Amount</dt>
                  <dd>
                    <span className="num">{kes}</span>
                    <button type="button" className="copy" onClick={() => copy("amount", kes)}>
                      {copied === "amount" ? "Copied" : "Copy"}
                    </button>
                  </dd>
                </div>
              </dl>
            </div>

            <div className="manual">
              <b>Or send manually</b>
              <ol>
                <li>Open the M-Pesa app, STK, or dial <strong>*334#</strong>.</li>
                <li>Choose <strong>Send Money</strong>.</li>
                <li>Enter the number <strong>{local(OWNER_PHONE)}</strong>.</li>
                <li>Enter the amount: <strong>{kes}</strong>.</li>
                <li>Enter your M-Pesa PIN and confirm.</li>
              </ol>
            </div>

            <form className="form tx" onSubmit={submit}>
              <label>
                M-Pesa transaction code
                <input
                  value={code}
                  onChange={(e) => (setError(""), setCode(cleanCode(e.target.value)))}
                  onPaste={onPaste}
                  placeholder="e.g. QGH7A1B2C3"
                  autoCapitalize="characters"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={10}
                />
              </label>
              <p className="hint">Use the code of a payment sent from, {user ? pretty(user.phone) : "the number you registered with"}.</p>
              {error && <p className="error" role="alert">{error}</p>}
              <div className="btn-row">
                <Button disabled={busy}>{request.transactionId ? "Update code" : "Submit code"}</Button>
                <Button type="button" variant="ghost" onClick={onClose}>I'll do this later</Button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}

function Profile() {
  const { user, refresh, logout } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState("deposit");
  const [requests, setRequests] = useState([]);
  const [withdrawals, setWithdrawals] = useState([]);
  const [info, setInfo] = useState(null); // limits, coin price and what is awaiting payment, from the server's settings
  const [coins, setCoins] = useState("10");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [wError, setWError] = useState("");
  const [wDone, setWDone] = useState(false);
  const [wBusy, setWBusy] = useState(false);
  const [paying, setPaying] = useState(null);
  const closeModal = useCallback(() => setPaying(null), []);

  useEffect(() => void (refresh(), api("buy").then((d) => setRequests(d.requests))), [refresh]);
  useEffect(() => {
    if (tab === "withdraw") api("withdraw").then((d) => (setWithdrawals(d.requests), setInfo(d))).catch(() => {});
  }, [tab]);
  if (!user) return null;

  const pay = (e) => {
    e.preventDefault();
    setError("");
    const amount = Number(coins);
    api("buy", { coins: amount })
      .then((d) => {
        setRequests(d.requests);
        setPaying(d.request ?? d.requests.findLast((r) => r.status === "pending" && r.coins === amount));
      })
      .catch((err) => setError(err.message));
  };

  const withdraw = (e) => {
    e.preventDefault();
    setWError("");
    setWDone(false);
    const n = Number(amount);
    if (!n) return setWError("Enter how many coins to withdraw.");
    if (n > user.coins) return setWError(`You only have ${user.coins} coins.`);
    if (info && n < info.limits.min) return setWError(`The minimum withdrawal is ${info.limits.min} coins.`);
    if (info && n > info.limits.max) return setWError(`The most you can withdraw at once is ${info.limits.max} coins.`);
    setWBusy(true);
    api("withdraw", { coins: n })
      .then((d) => (setWithdrawals(d.requests), setInfo(d), setAmount(""), setWDone(true), refresh()))
      .catch((err) => setWError(err.message))
      .finally(() => setWBusy(false));
  };

  const n = Number(amount);
  const preview = info && n >= info.limits.min && n <= info.limits.max ? quote(n, info.limits, info.coinPriceKes) : null;

  const switchTab = (t) => (setTab(t), setError(""), setWError(""), setWDone(false));

  return (
    <main className="page">
      <PageTop title="Profile" back="/" />
      <section className="card center">
        <Avatar name={user.nickname} size={84} />
        <h2>{user.nickname}</h2>
        <p className="coins"><strong>{user.coins}</strong> coins</p>
        {user.awaiting > 0 && <p className="hint">{user.awaiting} more awaiting withdrawal payment</p>}
      </section>

      <section className="card">
        <div className="tabs" role="tablist">
          {["deposit", "withdraw"].map((t) => (
            <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => switchTab(t)}>
              {t === "deposit" ? "Deposit" : "Withdraw"}
            </button>
          ))}
        </div>

        {tab === "deposit" ? (
          <form className="form" onSubmit={pay}>
            <label>Phone number<input value={pretty(user.phone)} readOnly /></label>
            <label>Coins<input inputMode="numeric" value={coins} onChange={(e) => setCoins(e.target.value.replace(/\D/g, ""))} /></label>
            {error && <p className="error" role="alert">{error}</p>}
            <Button>Initiate payment</Button>
          </form>
        ) : (
          <form className="form" onSubmit={withdraw}>
            <label>Pay out to<input value={pretty(user.phone)} readOnly /></label>
            <label>Coins to withdraw<input inputMode="numeric" value={amount} placeholder={`Up to ${user.coins}`} onChange={(e) => (setWDone(false), setWError(""), setAmount(e.target.value.replace(/\D/g, "")))} /></label>
            {info && (
              <p className="hint">
                Minimum {info.limits.min.toLocaleString("en-KE")} coins, up to {info.limits.max.toLocaleString("en-KE")} at once. Platform fee {info.limits.feePercent > 0 ? `${info.limits.feePercent}%${info.limits.feeMin ? ` (at least ${info.limits.feeMin})` : ""}` : `${info.limits.feeMin} coins`} on every withdrawal.
              </p>
            )}
            {preview && <p className="hint">Fee {preview.fee} {preview.fee === 1 ? "coin" : "coins"}. You receive <strong>{ksh(preview.kes)}</strong>.</p>}
            {wError && <p className="error" role="alert">{wError}</p>}
            {wDone && <p className="ok" role="status">Withdrawal requested. Its coins are held as awaiting payment until it is paid or returned.</p>}
            <Button disabled={wBusy}>Request withdrawal</Button>
            <p className="hint">By requesting a withdrawal you agree to the <Link to="/terms">terms &amp; conditions</Link>.</p>
          </form>
        )}
      </section>

      {tab === "deposit" && requests.length > 0 && (
        <section className="card">
          <h2>Payments</h2>
          <ul className="history list">
            {requests.map((r) => (
              <li key={r.id}>
                <Row kind="deposit" r={r} onOpen={r.status === "pending" ? () => setPaying(r) : undefined} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {tab === "withdraw" && withdrawals.length > 0 && (
        <section className="card">
          <h2>Withdrawals</h2>
          <ul className="history list">
            {withdrawals.map((r) => (
              <li key={r.id}>
                <Row kind="withdraw" r={r} onOpen={undefined} />
              </li>
            ))}
          </ul>
        </section>
      )}

      <Button variant="ghost" className="wide" onClick={() => logout().then(() => navigate({ to: "/auth" }))}>Sign out</Button>
      {paying && <PaymentModal request={paying} onClose={closeModal} onSubmitted={(d) => (setRequests(d.requests), refresh())} />}
    </main>
  );
}