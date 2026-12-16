import { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, UserCheck, UserX } from 'lucide-react';
import { PageHeader } from '../../components/layout/PageHeader';
import { Card } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badges';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/Modal';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { adminService, type AdminUser } from '../../api/admin';
import { ApiError } from '../../api/http';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { useI18n } from '../../i18n/I18nContext';
import type { AccountRole } from '../../types';

const PAGE_SIZE = 25;
const ROLES: AccountRole[] = ['parent', 'teacher', 'chw', 'admin'];

export function AdminUsersPage() {
  const { t, formatDate } = useI18n();
  const { user: me } = useAuth();
  const { notify } = useToast();
  const [role, setRole] = useState<AccountRole | ''>('');
  const [offset, setOffset] = useState(0);
  const [rows, setRows] = useState<AdminUser[] | null>(null);
  const [total, setTotal] = useState(0);
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState<AdminUser | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setFailed(false);
    setRows(null);
    try {
      const page = await adminService.users({ role: role || undefined, limit: PAGE_SIZE, offset });
      setRows(page.items);
      setTotal(page.total);
    } catch {
      setFailed(true);
    }
  }, [role, offset]);
  useEffect(() => { void load(); }, [load]);

  const changeStatus = async (u: AdminUser, active: boolean) => {
    setBusy(true);
    try {
      const updated = await adminService.setActive(u.id, active);
      setRows((prev) => prev?.map((r) => (r.id === updated.id ? updated : r)) ?? prev);
      notify(t(active ? 'admin.users.activated' : 'admin.users.deactivated', { name: u.full_name }));
      setPending(null);
    } catch (err) {
      notify(err instanceof ApiError && err.message ? err.message : t('error.generic'), 'error');
    } finally {
      setBusy(false);
    }
  };

  const statusBadge = (u: AdminUser) => (u.is_active
    ? <Badge tone="green">{t('admin.users.active')}</Badge>
    : <Badge tone="orange">{t('admin.users.inactive')}</Badge>);

  const action = (u: AdminUser) => {
    if (u.id === me?.id) return <span className="muted">{t('admin.users.you')}</span>;
    return u.is_active
      ? <Button size="sm" variant="ghost" icon={<UserX size={16} aria-hidden />} onClick={() => setPending(u)}>{t('admin.users.deactivate')}</Button>
      : <Button size="sm" variant="secondary" icon={<UserCheck size={16} aria-hidden />} loading={busy} onClick={() => changeStatus(u, true)}>{t('admin.users.activate')}</Button>;
  };

  const last = Math.min(offset + PAGE_SIZE, total);

  return (
    <div className="page">
      <PageHeader title={t('admin.users.title')} subtitle={t('admin.users.subtitle')} />

      <Card className="filters">
        <div className="filter-row">
          <div className="field">
            <label className="field-label" htmlFor="u-role">{t('admin.users.role')}</label>
            <select id="u-role" className="input" value={role}
              onChange={(e) => { setRole(e.target.value as AccountRole | ''); setOffset(0); }}>
              <option value="">{t('admin.users.allRoles')}</option>
              {ROLES.map((r) => <option key={r} value={r}>{t(`auth.role.${r}`)}</option>)}
            </select>
          </div>
        </div>
      </Card>

      <Card className="history-card">
        {failed ? (
          <ErrorState title={t('error.generic')} onRetry={load} retryLabel={t('common.retry')} />
        ) : rows === null ? (
          <div className="form-stack">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={44} />)}</div>
        ) : rows.length === 0 ? (
          <EmptyState title={t('admin.users.empty')} />
        ) : (
          <>
            <p className="history-count">{t('admin.users.count', { from: offset + 1, to: last, total })}</p>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t('admin.users.name')}</th>
                    <th scope="col">{t('admin.users.role')}</th>
                    <th scope="col">{t('admin.users.status')}</th>
                    <th scope="col">{t('admin.users.joined')}</th>
                    <th scope="col">{t('admin.users.lastLogin')}</th>
                    <th scope="col"><span className="sr-only">{t('admin.users.actions')}</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((u) => (
                    <tr key={u.id}>
                      <td>
                        <strong>{u.full_name}</strong>
                        <div className="muted">{u.email}</div>
                      </td>
                      <td>{t(`auth.role.${u.role}`)}</td>
                      <td>{statusBadge(u)}</td>
                      <td>{formatDate(u.created_at)}</td>
                      <td>{u.last_login_at ? formatDate(u.last_login_at, true) : <span className="muted">{t('admin.users.never')}</span>}</td>
                      <td className="num">{action(u)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {total > PAGE_SIZE && (
              <div className="admin-pager">
                <Button size="sm" variant="ghost" icon={<ChevronLeft size={16} aria-hidden />} disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>{t('admin.pager.prev')}</Button>
                <Button size="sm" variant="ghost" disabled={last >= total}
                  onClick={() => setOffset(offset + PAGE_SIZE)}>{t('admin.pager.next')}<ChevronRight size={16} aria-hidden /></Button>
              </div>
            )}
          </>
        )}
      </Card>

      <ConfirmDialog
        open={pending !== null}
        title={t('admin.users.confirmTitle')}
        message={pending ? t('admin.users.confirmBody', { name: pending.full_name, email: pending.email }) : ''}
        confirmLabel={t('admin.users.deactivate')}
        cancelLabel={t('common.cancel')}
        loading={busy}
        onConfirm={() => pending && changeStatus(pending, false)}
        onCancel={() => setPending(null)}
      />
    </div>
  );
}
