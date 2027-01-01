export function Mark({ size = 30 }: { size?: number }) {
  return (
    <svg className="mark" width={size * 1.5} height={size} viewBox="0 0 45 30" aria-hidden="true">
      <circle cx="16" cy="15" r="10.5" /><circle cx="27" cy="15" r="10.5" />
    </svg>
  );
}

/** A number printed twice, red and blue. It only reads clean when the two angles line up. */
export function Anaglyph({ children, apart = 0 }: { children: string; apart?: number }) {
  return <span className="anaglyph" data-text={children} style={{ '--apart': `${apart}px` } as React.CSSProperties}>{children}</span>;
}
