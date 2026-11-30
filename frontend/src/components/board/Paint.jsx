/** A painted shape with fine brush lines laid over it. */
export default function Paint({ as: Tag = "rect", color, ...props }) {
  return (
    <>
      <Tag fill={color} {...props} />
      <Tag fill="url(#hatch)" {...props} stroke="none" />
    </>
  );
}
