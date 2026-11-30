export default function Button({ variant = "solid", className = "", ...props }) {
  return <button className={`btn ${variant} ${className}`} {...props} />;
}
