import Segmented from "./Segmented";

const STAKES = [20, 50, 100];
const MINUTES = [3, 5, 10];

/** Basic: players and stake. Advanced (folded away): classic or quick, its length and, for friends, custom values. */
export default function MatchOptions({ value, onChange, coins, friends }) {
  const set = (key) => (v) => onChange({ ...value, [key]: v });
  const stake = friends && value.stakeCustom !== "" ? Number(value.stakeCustom) : value.stake;
  const minutes = friends && value.minutesCustom !== "" ? Number(value.minutesCustom) : value.minutes;
  return (
    <>
      <Segmented label="Players" value={value.size} onChange={set("size")} options={[2, 3, 4].map((n) => ({ value: n, label: n }))} />
      <Segmented label="Stake" value={value.stake} onChange={(v) => onChange({ ...value, stake: v, stakeCustom: "" })}
        options={[{ value: 0, label: "Free" }, ...STAKES.map((n) => ({ value: n, label: n, disabled: !friends && coins < n }))]} />
      <p className="summary">
        {value.size} players · {stake ? `${stake} coin${stake > 1 ? "s" : ""} each, winner takes all` : "free, just for fun"} · {value.mode === "quick" ? `${minutes} min quick` : "classic"}
      </p>
      <details className="advanced">
        <summary>Advanced</summary>
        <Segmented label="Game" value={value.mode} onChange={set("mode")} options={[{ value: "classic", label: "Classic" }, { value: "quick", label: "Quick" }]} />
        {value.mode === "quick" && friends && (
          <Segmented label="Quick length (minutes)" value={value.minutes} onChange={(v) => onChange({ ...value, minutes: v, minutesCustom: "" })} options={MINUTES.map((n) => ({ value: n, label: n }))} />
        )}
        {friends && (
          <label>Custom stake (coins)
            <input inputMode="numeric" value={value.stakeCustom} placeholder="e.g. 20" onChange={(e) => set("stakeCustom")(e.target.value.replace(/\D/g, ""))} />
          </label>
        )}
        {friends && value.mode === "quick" && (
          <label>Custom length (1 to 30 minutes)
            <input inputMode="numeric" value={value.minutesCustom} placeholder="e.g. 7" onChange={(e) => set("minutesCustom")(e.target.value.replace(/\D/g, ""))} />
          </label>
        )}
      </details>
    </>
  );
}

/** The message the server expects for these options. */
export const toRequest = (value, friends) => ({
  mode: value.mode,
  size: value.size,
  stake: friends && value.stakeCustom !== "" ? Number(value.stakeCustom) : value.stake,
  minutes: value.mode !== "quick" ? undefined : friends && value.minutesCustom !== "" ? Number(value.minutesCustom) : value.minutes,
});
