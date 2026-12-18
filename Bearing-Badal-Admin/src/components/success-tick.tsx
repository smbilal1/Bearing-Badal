import type { ReactNode } from "react";

/**
 * Animated success tick: a clean black check mark draws itself, then settles. With reduced
 * motion the finished tick appears without movement.
 */
export function SuccessTick({
  title,
  detail,
  children,
}: {
  title: string;
  detail?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="success-tick" role="status" aria-live="polite">
      <svg className="success-tick-badge" viewBox="0 0 52 52" aria-hidden="true">
        <path
          className="success-tick-check"
          d="M11 27.5 21.5 38 41.5 15"
          pathLength={1}
        />
      </svg>
      <strong>{title}</strong>
      {detail && <p>{detail}</p>}
      {children}
    </div>
  );
}
