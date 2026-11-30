export default function Segmented({ value, options, onChange, label }) {
  return (
    <fieldset className="seg">
      <legend>{label}</legend>
      {options.map((o) => (
        <button key={o.value} type="button" className={o.value === value ? "on" : ""} disabled={o.disabled} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </fieldset>
  );
}
