import { createContext, useContext } from "react";
import { useAuth } from "./useAuth";
import { useSocket } from "./useSocket";

const GameContext = createContext(null);

export function GameProvider({ children }) {
  const { user } = useAuth();
  return <GameContext.Provider value={useSocket(user)}>{children}</GameContext.Provider>;
}

export const useGame = () => useContext(GameContext);
