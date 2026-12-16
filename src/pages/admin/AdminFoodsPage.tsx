import { useCallback, useEffect, useMemo, useState } from 'react';
import { Info, Search } from 'lucide-react';
import { PageHeader } from '../../components/layout/PageHeader';
import { Card } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badges';
import { Alert, EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { FoodIllustration } from '../../components/food/FoodIllustration';
import { adminService, type AdminFood } from '../../api/admin';
import { useI18n } from '../../i18n/I18nContext';

/** Read-only view of the food catalogue, including foods that are currently unavailable. */
export function AdminFoodsPage() {
  const { t, formatNumber } = useI18n();
  const [foods, setFoods] = useState<AdminFood[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState('');

  const load = useCallback(async () => {
    setFailed(false);
    setFoods(null);
    try {
      setFoods(await adminService.foods());
    } catch {
      setFailed(true);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!foods || !q) return foods;
    return foods.filter((f) => [f.name_en, f.name_rw ?? '', f.code, f.category?.name_en ?? '']
      .some((v) => v.toLowerCase().includes(q)));
  }, [foods, query]);

  return (
    <div className="page">
      <PageHeader title={t('admin.foods.title')} subtitle={t('admin.foods.subtitle')} />

      <Card className="filters">
        <div className="filter-row">
          <div className="field">
            <label className="field-label" htmlFor="f-search">{t('admin.foods.search')}</label>
            <div className="input-icon">
              <Search size={18} aria-hidden />
              <input id="f-search" className="input" type="search" value={query} onChange={(e) => setQuery(e.target.value)}
                placeholder={t('admin.foods.searchPlaceholder')} />
            </div>
          </div>
        </div>
      </Card>

      <Card className="history-card">
        {failed ? (
          <ErrorState title={t('error.generic')} onRetry={load} retryLabel={t('common.retry')} />
        ) : shown === null ? (
          <div className="form-stack">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={44} />)}</div>
        ) : shown.length === 0 ? (
          <EmptyState title={t('admin.foods.empty')} />
        ) : (
          <>
            <p className="history-count">{t('admin.foods.count', { n: shown.length })}</p>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t('admin.foods.food')}</th>
                    <th scope="col">{t('admin.foods.category')}</th>
                    <th scope="col" className="num">{t('admin.foods.serving')}</th>
                    <th scope="col">{t('admin.foods.nutrition')}</th>
                    <th scope="col">{t('admin.foods.availability')}</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((f) => (
                    <tr key={f.id}>
                      <td>
                        <div className="admin-food">
                          <FoodIllustration food={f.code} size={36} />
                          <div>
                            <strong>{f.name_rw ?? f.name_en}</strong>
                            <div className="muted">{f.name_rw ? `${f.name_en} · ` : ''}<code>{f.code}</code></div>
                          </div>
                        </div>
                      </td>
                      <td>{f.category?.name_en ?? '—'}</td>
                      <td className="num">{f.standard_serving_g ? `${formatNumber(f.standard_serving_g)} g` : '—'}</td>
                      <td>{f.has_nutrition_data
                        ? <Badge tone="green">{t('admin.foods.hasData')}</Badge>
                        : <Badge tone="orange">{t('admin.foods.noData')}</Badge>}</td>
                      <td>{f.is_available
                        ? <Badge tone="green">{t('admin.foods.available')}</Badge>
                        : <Badge>{t('admin.foods.unavailable')}</Badge>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>

      <Alert kind="info" icon={<Info size={18} />}>{t('admin.foods.note')}</Alert>
    </div>
  );
}
