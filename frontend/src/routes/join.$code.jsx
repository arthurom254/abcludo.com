import { useEffect } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";

export const Route = createFileRoute("/join/$code")({ component: JoinByCode });

/** An invite link: park the code, the lobby joins with it once the socket is ready (after sign-in if needed). */
function JoinByCode() {
  const { code } = Route.useParams();
  const navigate = useNavigate();
  useEffect(() => {
    sessionStorage.setItem("join", code.toUpperCase());
    navigate({ to: "/" });
  }, [code, navigate]);
  return <p className="splash">Joining room…</p>;
}
