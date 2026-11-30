const star = "0,-2.2 .6,-.7 2.1,-.7 .9,.2 1.3,1.8 0,.9 -1.3,1.8 -.9,.2 -2.1,-.7 -.6,-.7";

/** A burst of gold stars where a pawn reached a safe cell or home. */
export default function Sparkle({ x, y }) {
  return (
    <g transform={`translate(${x} ${y})`} pointerEvents="none">
      {[0, 60, 120, 180, 240, 300].map((deg) => (
        <g key={deg} transform={`rotate(${deg})`}>
          <polygon className="spark" points={star} />
        </g>
      ))}
    </g>
  );
}
