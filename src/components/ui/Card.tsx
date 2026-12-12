import type { HTMLAttributes, ReactNode } from 'react';

export function Card({ className = '', children, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`card ${className}`} {...rest}>{children}</div>;
}

export function CardHeader({ title, subtitle, action, icon, as: Tag = 'h2' }: {
  title: ReactNode; subtitle?: ReactNode; action?: ReactNode; icon?: ReactNode; as?: 'h2' | 'h3';
}) {
  return (
    <div className="card-header">
      <div className="card-header-text">
        <Tag className="card-title">{icon}{title}</Tag>
        {subtitle && <p className="card-subtitle">{subtitle}</p>}
      </div>
      {action && <div className="card-header-action">{action}</div>}
    </div>
  );
}
