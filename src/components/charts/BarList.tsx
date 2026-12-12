import type { ReactNode } from 'react';

/** Ranked horizontal bars (HTML). Values are direct-labelled; one series, one colour. */
export function BarList({ items }: { items: { key: string; label: ReactNode; value: number; valueLabel: string; icon?: ReactNode }[] }) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return (
    <ul className="bar-list">
      {items.map((i) => (
        <li key={i.key} title={`${typeof i.label === 'string' ? i.label : ''} ${i.valueLabel}`}>
          {i.icon}
          <div className="bar-list-body">
            <div className="bar-list-row"><span>{i.label}</span><strong>{i.valueLabel}</strong></div>
            <div className="bar-track"><div className="bar-fill" style={{ width: `${(i.value / max) * 100}%` }} /></div>
          </div>
        </li>
      ))}
    </ul>
  );
}
