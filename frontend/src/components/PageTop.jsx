import { Link } from "@tanstack/react-router";

export default function PageTop({ title, back }) {
  return (
    <header className="top">
      {back ? <Link to={back}>‹ Back</Link> : <span />}
      <h1>{title}</h1>
      <span />
    </header>
  );
}
