import type { ReactNode } from 'react';

export function StatCard({ icon, label, value, sub, tone = 'green' }: { icon: ReactNode; label: string; value: ReactNode; sub?: ReactNode; tone?: 'green' | 'orange' | 'blue' | 'neutral' }) {
  return (
    <div className="card stat-card">
      <div className={`stat-icon stat-icon-${tone}`} aria-hidden>{icon}</div>
      <div>
        <p className="stat-label">{label}</p>
        <p className="stat-value">{value}</p>
        {sub && <p className="stat-sub">{sub}</p>}
      </div>
    </div>
  );
}
