/** A round animal face coloured from the name. `away` adds a small Android badge on its top right while a bot plays for them. */
export default function Avatar({ name = "", size = 72, ring = "#fff", away = false }) {
  const hue = [...name].reduce((h, ch) => h * 31 + ch.charCodeAt(0), 7) % 360;
  const fur = `hsl(${hue} 62% 52%)`;
  return (
    <span className="avatar" style={{ width: size, height: size, borderColor: ring }}>
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <rect width="64" height="64" fill={`hsl(${hue} 45% 28%)`} />
        <path d="M11 34L14 8L31 21ZM53 34L50 8L33 21Z" fill={fur} />
        <ellipse cx="32" cy="38" rx="21" ry="18" fill={fur} />
        <path d="M12 42Q32 70 52 42Q32 51 12 42Z" fill="#fff4e0" />
        <circle cx="24" cy="34" r="2.7" fill="#2a1408" />
        <circle cx="40" cy="34" r="2.7" fill="#2a1408" />
        <ellipse cx="32" cy="44" rx="3.2" ry="2.3" fill="#2a1408" />
      </svg>
      {away && (
        <svg className="android" viewBox="0 0 24 24" aria-label="Bot is playing">
          <circle cx="12" cy="12" r="11.5" fill="#fff" fillOpacity=".85" />
          <path fill="#3ddc84" d="M6 18c0 .55.45 1 1 1h1v3.5a1.5 1.5 0 0 0 3 0V19h2v3.5a1.5 1.5 0 0 0 3 0V19h1c.55 0 1-.45 1-1V8H6v10zM3.5 8A1.5 1.5 0 0 0 2 9.5v7a1.5 1.5 0 0 0 3 0v-7A1.5 1.5 0 0 0 3.5 8zm17 0A1.5 1.5 0 0 0 19 9.5v7a1.5 1.5 0 0 0 3 0v-7A1.5 1.5 0 0 0 20.5 8zm-4.97-5.84l1.3-1.3a.5.5 0 0 0-.7-.7l-1.48 1.48A5.97 5.97 0 0 0 12 1c-.96 0-1.86.23-2.66.63L7.85.15a.5.5 0 0 0-.7.7l1.31 1.31A5.97 5.97 0 0 0 6 7h12c0-2.08-1.06-3.9-2.47-4.84zM10 5H9V4h1v1zm5 0h-1V4h1v1z" transform="translate(3 3) scale(.75)" />
        </svg>
      )}
    </span>
  );
}
