export default function Modal({ title, onClose, children, wide }) {
  return (
    <div className="modal" role="dialog" aria-modal="true" onClick={onClose}>
      <div className={`sheet${wide ? " wide" : ""}`} onClick={(e) => e.stopPropagation()}>
        {title && <h2>{title}</h2>}
        {children}
      </div>
    </div>
  );
}
