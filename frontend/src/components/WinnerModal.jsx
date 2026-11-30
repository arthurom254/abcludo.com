import { PALETTE } from "../lib/layout";
import Avatar from "./Avatar";
import Button from "./Button";
import Modal from "./Modal";

export default function WinnerModal({ state, onAgain, onLeave }) {
  const names = state.winners.map((i) => (i === state.you ? "You" : state.players[i].name));
  const mine = state.winners.includes(state.you);
  return (
    <Modal>
      <Avatar name={state.players[state.winners[0]].name} size={84} ring={PALETTE[state.players[state.winners[0]].seat]} />
      <h2>{mine ? "You win!" : `${names.join(" & ")} won`}</h2>
      <p>{state.mode === "quick" && state.stats ? "Time is up, the highest progress wins." : "All four pieces are home."}</p>
      <Button onClick={onAgain}>Play again</Button>
      <Button variant="ghost" onClick={onLeave}>Back to lobby</Button>
    </Modal>
  );
}
