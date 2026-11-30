import { useEffect } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import RoomView from "../components/RoomView";
import { useGame } from "../hooks/useGame";

export const Route = createFileRoute("/room")({ component: RoomRoute });

/** The guard already shows a live game on any page; this only covers someone opening /room with no game. */
function RoomRoute() {
  const { state, ready } = useGame();
  const navigate = useNavigate();
  useEffect(() => void (ready && !state && navigate({ to: "/" })), [ready, state, navigate]);
  return state ? <RoomView /> : <p className="splash">Reconnecting…</p>;
}
