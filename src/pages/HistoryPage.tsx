import { hasNutrient } from '../utils/nutrition';
import { useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Camera, FilterX, ChevronRight, Search } from 'lucide-react';
import { PageHeader } from '../components/layout/PageHeader';
import { ButtonLink, Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../components/ui/States';
import { CategoryBadge, Badge } from '../components/ui/Badges';
import { MealThumb } from '../components/ui/MealThumb';
import { MealListItem, foodList } from '../components/MealListItem';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';

export function HistoryPage() {
  const { t, formatDate, formatNumber } = useI18n();
  const { status, meals, children, childById, reload } = useData();
  const [params, setParams] = useSearchParams();
  const childId = params.get('child') ?? '';
  const from = params.get('from') ?? '';
  const to = params.get('to') ?? '';
  const rangeError = from && to && from > to ? t('history.errRange') : '';

  const setParam = (k: string, v: string) => {
    if (v) params.set(k, v); else params.delete(k);
    setParams(params, { replace: true });
  };

  const filtered = useMemo(() => {
    if (rangeError) return [];
    return meals.filter((m) => {
      const local = new Date(m.createdAt);
      const localDay = `${local.getFullYear()}-${String(local.getMonth() + 1).padStart(2, '0')}-${String(local.getDate()).padStart(2, '0')}`;
      return (!childId || m.childId === childId) && (!from || localDay >= from) && (!to || localDay <= to);
    });
  }, [meals, childId, from, to, rangeError]);

  const hasFilters = !!(childId || from || to);

  return (
    <div className="page">
      <PageHeader title={t('history.title')} subtitle={t('history.subtitle')}
        actions={<ButtonLink to="/app/analyze" size="lg" icon={<Camera size={22} aria-hidden />}>{t('dash.analyzeNew')}</ButtonLink>} />

      <Card className="filters">
        <div className="filter-row">
          <div className="field">
            <label className="field-label" htmlFor="f-child">{t('history.child')}</label>
            <select id="f-child" className="input" value={childId} onChange={(e) => setParam('child', e.target.value)}>
              <option value="">{t('history.allChildren')}</option>
              {children.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label className="field-label" htmlFor="f-from">{t('history.from')}</label>
            <input id="f-from" type="date" className="input" value={from} max={to || undefined} onChange={(e) => setParam('from', e.target.value)} aria-invalid={!!rangeError || undefined} />
          </div>
          <div className="field">
            <label className="field-label" htmlFor="f-to">{t('history.to')}</label>
            <input id="f-to" type="date" className="input" value={to} min={from || undefined} onChange={(e) => setParam('to', e.target.value)} aria-invalid={!!rangeError || undefined} />
          </div>
          <div className="filter-actions">
            <Button variant="ghost" icon={<FilterX size={18} aria-hidden />} onClick={() => setParams({}, { replace: true })} disabled={!hasFilters}>{t('history.clear')}</Button>
          </div>
        </div>
        {rangeError && <p className="field-error" role="alert">{rangeError}</p>}
      </Card>

      {status === 'error' ? (
        <ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} />
      ) : status !== 'ready' ? (
        <div className="stack">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={76} radius={14} />)}</div>
      ) : meals.length === 0 ? (
        <Card><EmptyState icon={<Camera size={28} />} title={t('history.emptyTitle')} body={t('history.emptyBody')}
          action={<ButtonLink to="/app/analyze">{t('dash.analyzeNew')}</ButtonLink>} /></Card>
      ) : filtered.length === 0 ? (
        <Card><EmptyState icon={<Search size={28} />} title={t('history.emptyFiltered')}
          action={<Button variant="secondary" onClick={() => setParams({}, { replace: true })}>{t('history.clear')}</Button>} /></Card>
      ) : (
        <Card className="history-card">
          <p className="history-count" aria-live="polite">{t('history.count', { n: filtered.length })}</p>
          <div className="table-wrap history-table">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t('history.colPhoto')}</th>
                  <th scope="col">{t('history.colDate')}</th>
                  <th scope="col">{t('history.colChild')}</th>
                  <th scope="col">{t('history.colFoods')}</th>
                  <th scope="col" className="num">{t('history.colKcal')}</th>
                  <th scope="col">{t('history.colRating')}</th>
                  <th scope="col"><span className="sr-only">{t('history.view')}</span></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((m) => (
                  <tr key={m.id}>
                    <td><MealThumb meal={m} size={52} alt={foodList(m)} /></td>
                    <td>
                      <div>{formatDate(m.createdAt)}</div>
                      <div className="muted small">{t(`meal.${m.mealType}`)}</div>
                    </td>
                    <td>{childById(m.childId)?.name ?? '—'}</td>
                    <td>
                      {foodList(m)}
                      {m.isSample && <> <Badge>{t('common.sample')}</Badge></>}
                    </td>
                    <td className="num">{hasNutrient(m, 'kcal') ? `${formatNumber(m.totals.kcal)} kcal` : '—'}</td>
                    <td><CategoryBadge category={m.category} size="sm" /></td>
                    <td>
                      <Link to={`/app/meals/${m.id}`} className="btn btn-secondary btn-sm">
                        <span>{t('history.view')}</span><ChevronRight size={16} aria-hidden />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="meal-list history-list">
            {filtered.map((m) => <MealListItem key={m.id} meal={m} />)}
          </ul>
        </Card>
      )}
    </div>
  );
}
