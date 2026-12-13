/** boxd mark: a stacked "box" — white outline with an accent-filled box. */
export function Logo({
  size = 22,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <rect
        x="2.6"
        y="2.6"
        width="18.8"
        height="18.8"
        rx="5.4"
        stroke="currentColor"
        strokeWidth="2.4"
      />
      <rect x="12.2" y="12.2" width="17.2" height="17.2" rx="4.8" fill="#4a9dff" />
    </svg>
  );
}