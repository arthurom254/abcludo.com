export default function Defs() {
  return (
    <defs>
      {/* fine, regular brush lines, not pencil scribble */}
      <pattern id="hatch" width="3.2" height="3.2" patternUnits="userSpaceOnUse" patternTransform="rotate(-38)">
        <path d="M0 1.6H3.2" stroke="#fff" strokeOpacity=".2" strokeWidth=".4" />
      </pattern>
    </defs>
  );
}
