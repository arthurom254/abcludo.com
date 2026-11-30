import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider, createRouter } from "@tanstack/react-router";
import { routeTree } from "./routeTree.gen";
import { DICE_FACES, DICE_FRAMES } from "./components/diceAssets";
import { preload } from "./lib/preload";
import "./styles.css";

preload([...DICE_FRAMES, ...Object.values(DICE_FACES)]);

const router = createRouter({ routeTree });

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
