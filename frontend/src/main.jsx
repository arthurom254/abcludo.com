import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider, createRouter } from "@tanstack/react-router";
import { routeTree } from "./routeTree.gen";
import { DICE_FACES, DICE_FRAMES } from "./components/diceAssets";
import { preload } from "./lib/preload";
import { preloadReactions } from "./lib/reactions";
import "./styles.css";

preload([...DICE_FRAMES, ...Object.values(DICE_FACES)]);
preloadReactions();

// a game is not a document: no text selection (see styles.css) and no browser context menu, except in text fields
document.addEventListener("contextmenu", (e) => !e.target.closest("input, textarea") && e.preventDefault());

const router = createRouter({ routeTree });

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
