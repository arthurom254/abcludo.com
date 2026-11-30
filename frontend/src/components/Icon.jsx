const PATHS = {
  x: <path d="M5 5l14 14M19 5L5 19" />,
  stats: <path d="M4 6h16M4 12h11M4 18h7" />,
  smile: <><circle cx="12" cy="12" r="9" /><path d="M8 14c1 2.5 7 2.5 8 0M9 9.5h.01M15 9.5h.01" /></>,
  chat: <path d="M4 5h16v11H10l-5 4v-4H4z" />,
  sound: <path d="M4 9v6h4l5 4V5L8 9zM16 9c1.6 1.6 1.6 4.4 0 6" />,
  mute: <path d="M4 9v6h4l5 4V5L8 9zM16 9l5 6M21 9l-5 6" />,
  bot: <path d="M5 9h14v10H5zM9 13h.01M15 13h.01M12 5v4M10 17h4" />,
  send: <path d="M4 12l16-8-6 16-3-7z" />,
};

export default function Icon({ name, size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {PATHS[name]}
    </svg>
  );
}
