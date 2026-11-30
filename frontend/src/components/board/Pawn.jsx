/** A small glossy pawn drawn around (0, 0). */
export default function Pawn({ color }) {
  return (
    <g className="pawn" stroke="#000" strokeOpacity=".6" strokeWidth=".35">
      <ellipse cy="3.7" rx="3.9" ry="1.3" fill="#000" fillOpacity=".35" stroke="none" />
      <path d="M-3.5 3.5C-3.3.7-1.8.2-1.3-1.2H1.3C1.8.2 3.3.7 3.5 3.5Z" fill={color} />
      <path d="M-3.5 3.5C-3.3.7-1.8.2-1.3-1.2H-.2C-1 .6-1.2 2-1.1 3.5Z" fill="#fff" fillOpacity=".2" stroke="none" />
      <circle cy="-2.8" r="2.6" fill={color} />
      <ellipse cx="-.9" cy="-3.8" rx=".9" ry=".6" fill="#fff" fillOpacity=".65" stroke="none" />
    </g>
  );
}
