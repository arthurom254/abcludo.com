import Pawn from "./Pawn";

/** A pawn at a board position. `active` pulses and can be picked; `returning` is the slow flight home after a capture. */
export default function Piece({ x, y, s, color, active, returning, onClick }) {
  return (
    <g
      className={`piece${active ? " active" : ""}${returning ? " returning" : ""}`}
      style={{ transform: `translate(${x}px, ${y}px) scale(${s})` }}
      onClick={active ? onClick : undefined}
    >
      {active && <circle className="halo" r="6.4" />}
      <Pawn color={color} />
    </g>
  );
}
