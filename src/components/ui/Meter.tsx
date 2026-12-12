/** Horizontal progress meter (value 0..max). Text label is always rendered next to it by callers. */
export function Meter({ value, max = 100, tone = 'green', label }: { value: number; max?: number; tone?: 'green' | 'orange' | 'red' | 'gray'; label?: string }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className={`meter meter-${tone}`} role="meter" aria-valuemin={0} aria-valuemax={max} aria-valuenow={Math.round(value)} aria-label={label}>
      <div className="meter-fill" style={{ width: `${pct}%` }} />
    </div>
  );
}
