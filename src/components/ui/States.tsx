import type { ReactNode } from 'react';
import { AlertTriangle, Inbox } from 'lucide-react';
import { Button } from './Button';

export function EmptyState({ title, body, action, icon }: { title: string; body?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="state-box">
      <div className="state-icon">{icon ?? <Inbox size={28} aria-hidden />}</div>
      <h3>{title}</h3>
      {body && <p>{body}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ title, body, onRetry, retryLabel }: { title: string; body?: string; onRetry?: () => void; retryLabel?: string }) {
  return (
    <div className="state-box state-error" role="alert">
      <div className="state-icon"><AlertTriangle size={28} aria-hidden /></div>
      <h3>{title}</h3>
      {body && <p>{body}</p>}
      {onRetry && <Button variant="secondary" onClick={onRetry}>{retryLabel}</Button>}
    </div>
  );
}

export function Alert({ kind = 'info', icon, children }: { kind?: 'info' | 'warning' | 'error' | 'success'; icon?: ReactNode; children: ReactNode }) {
  return (
    <div className={`alert alert-${kind}`} role={kind === 'error' ? 'alert' : undefined}>
      {icon && <span className="alert-icon">{icon}</span>}
      <div>{children}</div>
    </div>
  );
}

export function Skeleton({ height = 16, width = '100%', radius = 8 }: { height?: number; width?: number | string; radius?: number }) {
  return <span className="skeleton" style={{ height, width, borderRadius: radius }} aria-hidden />;
}
