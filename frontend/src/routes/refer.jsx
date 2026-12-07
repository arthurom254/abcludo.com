import { Link, createFileRoute } from "@tanstack/react-router";
import Button from "../components/Button";
import PageTop from "../components/PageTop";
import "../refer.css";

export const Route = createFileRoute("/refer")({ component: Refer });

const AFFILIATE_URL = "rabbitam.com";
const RATE = 7;
const DAYS = 7;

const steps = [
  [`Join the affiliate program`, `Sign up on ${AFFILIATE_URL} first. That is how your referrals are tracked back to you.`],
  ["Challenge a friend", "Start a challenge and send your game link on WhatsApp."],
  ["They register and play", "Your friend signs up through your link and joins your game."],
  ["You earn", `You get ${RATE}% of everything they deposit in their first ${DAYS} days.`],
];

function Refer() {
  return (
    <main className="page">
      <PageTop title="Refer & earn" back="/" />

      <section className="card center">
        <p className="coins"><strong>{RATE}%</strong></p>
        <h2>Earn from your friends' deposits</h2>
        <p className="hint">
          When someone registers through your game link, you earn {RATE}% of all their deposits for their first {DAYS} days.
        </p>
      </section>

      <section className="card">
        <h2>How it works</h2>
        <ol className="refer-steps">
          {steps.map(([title, text]) => (
            <li key={title}>
              <div>
                <b>{title}</b>
                <span>{text}</span>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="card">
        <h2>Good to know</h2>
        <ul className="refer-notes">
          <li>You must join the affiliate program <strong>before</strong> you challenge a friend. Friends who join without it can't be tracked to you.</li>
          <li>Only new sign-ups through your link count.</li>
          <li>Earnings cover deposits made in the first {DAYS} days after your friend registers.</li>
          <li>We track each sign-up and report it to {AFFILIATE_URL}, where you can follow your earnings.</li>
        </ul>
      </section>

      <div className="refer-cta">
        {AFFILIATE_URL ? (
          <a className="btn solid wide" href={"https://" + AFFILIATE_URL} target="_blank" rel="noopener noreferrer">Join the affiliate program</a>
        ) : (
          <Button disabled>Affiliate program opening soon</Button>
        )}
        <Link to="/" className="btn ghost wide">Challenge a friend</Link>
      </div>
    </main>
  );
}