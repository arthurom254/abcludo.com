import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import PageTop from "../components/PageTop";
import { api } from "../lib/api";
import { ksh, quote } from "../lib/fees";
import "../terms.css";

export const Route = createFileRoute("/terms")({ component: Terms });

const coinsLabel = (n) => `${n.toLocaleString("en-KE")} ${n === 1 ? "coin" : "coins"}`;

/** Every number on this page comes from the server's settings (GET /api/terms). Nothing is typed in here. */
function Terms() {
  const [terms, setTerms] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => void api("terms").then(setTerms).catch((e) => setError(e.message)), []);

  return (
    <main className="page">
      <PageTop title="Terms & conditions" back="/profile" />
      {error && <p className="error" role="alert">{error}</p>}
      {!terms && !error && <p className="hint">Loading…</p>}
      {terms && <Body t={terms} />}
    </main>
  );
}

function Body({ t }) {
  const { withdraw: w, buy: b, coinPriceKes: price } = t;
  const sample = Math.min(w.max, Math.max(w.min, 100));
  const q = quote(sample, w, price);
  const flat = w.feePercent <= 0; // a fixed fee only
  const fee = flat ? `a flat ${coinsLabel(w.feeMin)}` : `${w.feePercent}% of the coins you withdraw${w.feeMin > 0 ? `, and never less than ${coinsLabel(w.feeMin)}` : ""}`;

  return (
    <>
      <section className="card">
        <h2>Withdrawals at a glance</h2>
        <dl className="terms-figures">
          <div><dt>Minimum withdrawal</dt><dd>{coinsLabel(w.min)}<small>{ksh(w.min * price)}</small></dd></div>
          <div><dt>Maximum per withdrawal</dt><dd>{coinsLabel(w.max)}<small>{ksh(w.max * price)}</small></dd></div>
          <div><dt>Daily limit</dt><dd>{coinsLabel(w.dailyMax)}<small>in any 24 hours</small></dd></div>
          <div><dt>Platform fee</dt><dd>{flat ? coinsLabel(w.feeMin) : `${w.feePercent}%`}<small>{flat ? "flat, on every withdrawal" : w.feeMin > 0 ? `at least ${coinsLabel(w.feeMin)}` : "of the coins withdrawn"}</small></dd></div>
          <div><dt>Value of a coin</dt><dd>{ksh(price)}</dd></div>
        </dl>
      </section>

      <section className="card">
        <h2>How withdrawals work</h2>
        <ul className="terms-notes">
          <li>The platform charges a fee on <strong>every</strong> withdrawal: {fee}. The fee is taken from the amount you withdraw, so you receive the coins left after it, at {ksh(price)} a coin.</li>
          <li>The smallest withdrawal is {coinsLabel(w.min)} and the largest is {coinsLabel(w.max)}. Over any 24 hours you can request up to {coinsLabel(w.dailyMax)} in total, and have {w.maxPending} {w.maxPending === 1 ? "withdrawal" : "withdrawals"} awaiting payment at a time.</li>
          <li>When you request a withdrawal the coins leave your balance straight away and wait as <strong>awaiting payment</strong>. You cannot play with them or withdraw them again until the request is paid or returned.</li>
          <li>We pay to the M-Pesa number you registered with. Once the payment is sent, the request shows as <strong>Paid</strong>.</li>
          <li>If a withdrawal cannot be paid it is <strong>returned</strong>: all of its coins, fee included, go back to your balance. The fee is only charged when you are paid.</li>
        </ul>
        <p className="terms-example">
          Example: withdraw <strong>{coinsLabel(sample)}</strong>. The fee is <strong>{coinsLabel(q.fee)}</strong>, so you receive <strong>{coinsLabel(q.net)}</strong> = <strong>{ksh(q.kes)}</strong> on M-Pesa.
        </p>
      </section>

      <section className="card">
        <h2>Deposits</h2>
        <ul className="terms-notes">
          <li>You can buy {coinsLabel(b.min)} to {coinsLabel(b.max)} at a time, at {ksh(price)} a coin. Send exactly the amount shown for your request.</li>
          <li>Pay from the phone number you registered with, then enter the M-Pesa transaction code. A code paid from another number cannot be used, and each code works once.</li>
          <li>Your coins are added as soon as we receive the payment confirmation.</li>
        </ul>
      </section>
    </>
  );
}
