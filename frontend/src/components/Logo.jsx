import LOGO from "../assets/logo.png";

/** The ABC Ludo logo, used wherever the plain "Ludo" title used to be. */
export default function Logo({ height = 38 }) {
  return <img className="logo" src={LOGO} height={height} alt="ABC Ludo" />;
}
