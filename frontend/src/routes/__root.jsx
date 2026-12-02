import { Outlet, createRootRoute } from "@tanstack/react-router";
import AuthScreen from "../components/AuthScreen";
import { AuthProvider, useAuth } from "../hooks/useAuth";
import RoomView from "../components/RoomView";
import { GameProvider, useGame } from "../hooks/useGame";

export const Route = createRootRoute({
  errorComponent: ({ error }) => (
    <p className="splash">Something went wrong: {error.message}. Reload the page to continue.</p>
  ),
  component: () => (
    <AuthProvider>
      <GameProvider>
        <Guard />
      </GameProvider>
    </AuthProvider>
  ),
});

/** Signed-out visitors see the sign-in screen right where they are (no redirect, so an invite link is kept).
 *  Signed-in players with a live game are put straight back in it. */
function Guard() {
  const { user } = useAuth();
  const { state, answered } = useGame();
  if (user === undefined) return <p className="splash">Loading…</p>;
  if (!user) return <AuthScreen />;
  if (user.game && !state && !answered) return <p className="splash">Resuming your game…</p>; // retrieve first: never flash the lobby
  return state ? <RoomView /> : <Outlet />; // a live game takes over wherever you are: one game at a time, and coming back puts you in it
}
