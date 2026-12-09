import "../css/auth.css";
import { useEffect, useState } from "react";
import { useNavigate } from "@tanstack/react-router";
import Button from "./Button";
import { useAuth } from "../hooks/useAuth";
import LOGO from "../assets/logo.png";
/** Sign in / create account. The guard shows it wherever a signed-out visitor lands, so invite links survive. */
export default function AuthScreen() {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();

  const [signup, setSignup] = useState(false);
  const [form, setForm] = useState({
    phone: "",
    nickname: "",
    password: "",
    ageConfirmed: false,
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user) navigate({ to: "/" });
  }, [user, navigate]);

  const set = (key) => (e) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const toggleAge = (e) =>
    setForm((prev) => ({ ...prev, ageConfirmed: e.target.checked }));

  const submit = async (e) => {
    e.preventDefault();
    setError("");

    if (signup && !form.ageConfirmed) {
      setError("You must confirm that you are 18 or older to create an account.");
      return;
    }

    setLoading(true);

    try {
      await (signup ? register : login)(form);
    } catch (err) {
      setError(err.message || "Something went wrong. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="auth-page">
      {/* LEFT: Visual section */}
      <section className="auth-visual">
        <div className="auth-visual-content">
          <div className="auth-brand">
            <img width={200} src={LOGO} alt="ABC Ludo Logo" />
          </div>

          <div className="auth-hero">
            <span className="hero-tag">ROLL, PLAY, WIN</span>
            <h1>
              Your next
              <br />
              <span>great game</span>
              <br />
              starts here.
            </h1>
            <p>
              Bring your friends together, roll the dice,
              and make every move count.
            </p>
          </div>

          <div className="auth-board-art" aria-hidden="true">
            <div className="art-board">
              <div className="art-home red">
                <i /><i /><i /><i />
              </div>
              <div className="art-home green">
                <i /><i /><i /><i />
              </div>
              <div className="art-home yellow">
                <i /><i /><i /><i />
              </div>
              <div className="art-home blue">
                <i /><i /><i /><i />
              </div>
              <div className="art-center">★</div>
              <div className="art-die">⚄</div>
            </div>
          </div>

          <div className="auth-visual-footer">
            <span>Powered by betafrix.com</span>
          </div>
        </div>
      </section>

      {/* RIGHT: Form section */}
      <section className="auth-form-side">
        <div className="auth-form-container">
          <div className="mobile-brand">
            <img width={150} src={LOGO} alt="ABC Ludo Logo" />
          </div>

          <div className="auth-heading">
            <span className="auth-eyebrow">
              {signup ? "JOIN THE GAME" : "WELCOME BACK"}
            </span>

            <h2>
              {signup ? "Create your account" : "Let's play!"}
            </h2>

            <p>
              {signup
                ? "Create your account and get ready to play."
                : "Sign in to continue your Ludo adventure."}
            </p>
          </div>

          <form className="auth-form" onSubmit={submit}>
            <label>
              Phone number
              <input
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                placeholder="0712 345 678"
                value={form.phone}
                onChange={set("phone")}
                required
              />
            </label>

            {signup && (
              <label>
                Nickname
                <input
                  type="text"
                  maxLength={14}
                  autoComplete="nickname"
                  placeholder="What should we call you?"
                  value={form.nickname}
                  onChange={set("nickname")}
                  required
                />
              </label>
            )}

            <label>
              Password
              <input
                type="password"
                autoComplete={
                  signup ? "new-password" : "current-password"
                }
                minLength={6}
                placeholder="Enter your password"
                value={form.password}
                onChange={set("password")}
                required
              />
            </label>

            {signup && (
              <label className="auth-check">
                <input
                  type="checkbox"
                  checked={form.ageConfirmed}
                  onChange={toggleAge}
                  required
                />
                <span>I confirm that I am 18 years or older.</span>
              </label>
            )}

            {error && (
              <p className="error" role="alert">{error}</p>
            )}

            <Button disabled={loading}>
              {loading
                ? "Please wait..."
                : signup
                  ? "Create account →"
                  : "Sign in →"}
            </Button>

            <p className="auth-switch">
              {signup
                ? "Already have an account?"
                : "New to ABCLudo?"}
              <button
                type="button"
                onClick={() => {
                  setSignup(!signup);
                  setError("");
                }}
              >
                {signup ? "Sign in" : "Create an account"}
              </button>
            </p>
          </form>

        </div>
      </section>
    </main>
  );
}