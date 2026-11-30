import Icon from "./Icon";

export default function IconButton({ name, label, dot, on, ...props }) {
  return (
    <button className={`round${on ? " on" : ""}`} aria-label={label} title={label} {...props}>
      <Icon name={name} />
      {dot && <i className="notify" />}
    </button>
  );
}
