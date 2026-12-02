import Button from "./Button";
import Modal from "./Modal";
import Table from "./Table";
import Waiting from "./Waiting";
import { useGame } from "../hooks/useGame";

/** Whatever stage the player's live game is in: waiting room, table, or a closed room. */
export default function RoomView() {
  const { state, send, leave } = useGame();
  if (state.status === "cancelled")
    return (
      <Modal title="Room closed">
        <p>The match was cancelled and any stake was refunded.</p>
        <Button onClick={leave}>Back to lobby</Button>
      </Modal>
    );
  if (state.status === "waiting") return <Waiting state={state} onLeave={leave} />;
  const again = () => {
    send({ type: "leave" });
    send({ type: "join", mode: state.mode, size: state.size, stake: state.stake });
  };
  return <Table state={state} send={send} onLeave={leave} onAgain={again} />;
}
