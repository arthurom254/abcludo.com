import IconButton from "./IconButton";

/** The few round wooden buttons around the board. No coins or profile here, just the game. */
export default function TopBar({ onExit, sound, onSound, onStats, onReact, onChat, unread, bot, onBot }) {
  return (
    <nav className="topbar">
      <IconButton name="x" label="Leave game" onClick={onExit} />
      <span className="grow" />
      <IconButton name="stats" label="Dice statistics" onClick={onStats} />
      <IconButton name="smile" label="Reactions" onClick={onReact} />
      <IconButton name="chat" label="Chat" onClick={onChat} dot={unread} />
      <IconButton name={sound ? "sound" : "mute"} label="Sound" onClick={onSound} />
      <IconButton name="bot" label="My bot" onClick={onBot} on={bot} />
    </nav>
  );
}
