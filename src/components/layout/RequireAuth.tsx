import { Navigate, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useAuth } from '../../context/AuthContext';

/**
 * Requires a signed-in user and keeps each role in its own area:
 * administrators use /admin (platform management), everyone else uses /app (children and meals).
 */
export function RequireAuth({ children, area = 'care' }: { children: ReactNode; area?: 'care' | 'admin' }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  const isAdmin = user.role === 'admin';
  if (area === 'care' && isAdmin) return <Navigate to="/admin" replace />;
  if (area === 'admin' && !isAdmin) return <Navigate to="/app" replace />;
  return <>{children}</>;
}

/** Where a signed-in user's home is. */
export const homePath = (role: string | undefined) => (role === 'admin' ? '/admin' : '/app');
