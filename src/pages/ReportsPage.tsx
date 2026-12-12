import { useMemo, useState } from 'react';
import { ClipboardList, Flame, ShieldCheck, Utensils, BarChart3, Info } from 'lucide-react';
import { PageHeader } from '../components/layout/PageHeader';
import { Card, CardHeader } from '../components/ui/Card';
import { StatCard } from '../components/ui/StatCard';
import { EmptyState, ErrorState, Skeleton, Alert } from '../components/ui/States';
import { CATEGORY_ICONS } from '../components/ui/Badges';
import { ButtonLink } from '../components/ui/Button';
import { LineChart } from '../components/charts/LineChart';
import { ColumnChart } from '../components/charts/ColumnChart';
import { BarList } from '../components/charts/BarList';
import { FoodIllustration } from '../components/food/FoodIllustration';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';
import { FOODS } from '../data/foods';
import type { FoodKey, MealAnalysis, NutritionCategory } from '../types';

type Period = '4w' | '3m' | 'all';
const CATS: NutritionCategory[] = ['balanced', 'needs_improvement', 'limited'];

function weekStart(d: Date) {
  const x = new Date(d);
  x.setHours(0, 0, 0, 0);
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); // Monday
  return x;
}

export function ReportsPage() {
  const { t, formatShortDate, formatDate, formatNumber } = useI18n();
  const { status, meals, children, childById, reload } = useData();
  const [period, setPeriod] = useState<Period>('4w');
  const [childId, setChildId] = useState('');

  const data = useMemo(() => {
    const cutoff = period === '4w' ? Date.now() - 28 * 864e5 : period === '3m' ? Date.now() - 91 * 864e5 : 0;
    const list = meals
      .filter((m) => new Date(m.createdAt).getTime() >= cutoff && (!childId || m.childId === childId))
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt));

    // Weekly buckets (continuous, including empty weeks).
    const weeks: { start: Date; meals: MealAnalysis[] }[] = [];
    if (list.length) {
      const first = weekStart(new Date(list[0].createdAt));
      const last = weekStart(new Date());
      for (let d = new Date(first); d <= last; d.setDate(d.getDate() + 7)) weeks.push({ start: new Date(d), meals: [] });
      list.forEach((m) => {
        const ws = weekStart(new Date(m.createdAt)).getTime();
        weeks.find((w) => w.start.getTime() === ws)?.meals.push(m);
      });
    }
    const avg = (arr: MealAnalysis[], f: (m: MealAnalysis) => number) => (arr.length ? arr.reduce((s, m) => s + f(m), 0) / arr.length : 0);

    const foodCounts = new Map<FoodKey, number>();
    list.forEach((m) => m.foods.forEach((f) => foodCounts.set(f.key, (foodCounts.get(f.key) ?? 0) + 1)));
    const topFoods = [...foodCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6);
    const catCounts = CATS.map((c) => ({ c, n: list.filter((m) => m.category === c).length }));

    return { list, weeks, avg, topFoods, catCounts };
  }, [meals, period, childId]);

  const { list, weeks, avg, topFoods, catCounts } = data;
  const weeksWithMeals = weeks.filter((w) => w.meals.length);
  const balancedN = catCounts[0].n;

  return (
    <div className="page">
      <PageHeader title={t('reports.title')} subtitle={t('reports.subtitle')} />

      <Card className="filters">
        <div className="filter-row">
          <div className="field">
            <label className="field-label" htmlFor="r-child">{t('history.child')}</label>
            <select id="r-child" className="input" value={childId} onChange={(e) => setChildId(e.target.value)}>
              <option value="">{t('history.allChildren')}</option>
              {children.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <fieldset className="field">
            <legend className="field-label">{t('reports.period')}</legend>
            <div className="segmented">
              {(['4w', '3m', 'all'] as Period[]).map((p) => (
                <label key={p} className={period === p ? 'active' : ''}>
                  <input type="radio" name="period" checked={period === p} onChange={() => setPeriod(p)} />
                  {t(p === '4w' ? 'reports.p4w' : p === '3m' ? 'reports.p3m' : 'reports.pAll')}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
      </Card>

      {status === 'error' ? (
        <ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} />
      ) : status !== 'ready' ? (
        <div className="report-grid">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={260} radius={20} />)}</div>
      ) : list.length < 2 ? (
        <Card><EmptyState icon={<BarChart3 size={28} />} title={t('reports.emptyTitle')} body={t('reports.emptyBody')}
          action={<ButtonLink to="/app/analyze">{t('dash.analyzeNew')}</ButtonLink>} /></Card>
      ) : (
        <>
          <section className="stat-grid">
            <StatCard icon={<ClipboardList size={24} />} label={t('reports.kpiMeals')} value={formatNumber(list.length)} />
            <StatCard icon={<Flame size={24} />} label={t('reports.kpiAvgKcal')} value={`${formatNumber(avg(list, (m) => m.totals.kcal))} kcal`} tone="orange" />
            <StatCard icon={<ShieldCheck size={24} />} label={t('reports.kpiBalanced')} value={`${Math.round((balancedN / list.length) * 100)}%`} sub={`${balancedN} / ${list.length}`} />
            <StatCard icon={<Utensils size={24} />} label={t('reports.kpiTopFood')} value={topFoods[0] ? FOODS[topFoods[0][0]].localName : '—'} tone="blue"
              sub={topFoods[0] ? `${topFoods[0][1]}×` : undefined} />
          </section>

          <div className="report-grid">
            <Card className="span-2">
              <CardHeader title={t('reports.kcalTrend')} subtitle={t('reports.kcalTrendSub')} />
              <LineChart
                ariaLabel={t('reports.kcalTrend')}
                unit="kcal"
                formatX={(x) => formatShortDate(new Date(x).toISOString())}
                data={list.map((m) => ({
                  x: new Date(m.createdAt).getTime(),
                  y: m.totals.kcal,
                  label: `${formatDate(m.createdAt)} · ${t(`meal.${m.mealType}`)}`,
                  detail: childId ? undefined : childById(m.childId)?.name,
                }))}
              />
            </Card>

            <Card>
              <CardHeader title={t('reports.history')} subtitle={t('reports.historySub')} />
              <ColumnChart
                ariaLabel={t('reports.history')}
                data={weeks.map((w) => ({
                  key: w.start.toISOString(),
                  label: formatShortDate(w.start.toISOString()),
                  value: w.meals.length,
                  tooltip: t('reports.meals', { n: w.meals.length }),
                }))}
              />
            </Card>

            <Card>
              <CardHeader title={t('reports.categoryDist')} />
              <div className="dist-bar" role="img" aria-label={catCounts.map(({ c, n }) => `${t(`category.${c}`)}: ${n}`).join(', ')}>
                {catCounts.map(({ c, n }) => n > 0 && <span key={c} className={`dist-${c}`} style={{ flexGrow: n }} />)}
              </div>
              <ul className="dist-legend">
                {catCounts.map(({ c, n }) => {
                  const Icon = CATEGORY_ICONS[c];
                  return (
                    <li key={c}>
                      <span className={`dist-swatch dist-${c}`} aria-hidden><Icon size={14} /></span>
                      <span>{t(`category.${c}`)}</span>
                      <strong>{n}</strong>
                      <span className="muted">{Math.round((n / list.length) * 100)}%</span>
                    </li>
                  );
                })}
              </ul>
            </Card>

            <Card className="span-2">
              <CardHeader title={t('reports.nutrientTrends')} subtitle={t('reports.nutrientTrendsSub')} />
              <div className="small-multiples">
                <div>
                  <h3 className="chart-title">{t('reports.proteinG')}</h3>
                  <LineChart ariaLabel={t('reports.proteinG')} unit="g" digits={1} height={180}
                    formatX={(x) => formatShortDate(new Date(x).toISOString())}
                    data={weeksWithMeals.map((w) => ({
                      x: w.start.getTime(), y: avg(w.meals, (m) => m.totals.protein),
                      label: t('reports.weekOf', { date: formatShortDate(w.start.toISOString()) }), detail: t('reports.meals', { n: w.meals.length }),
                    }))} />
                </div>
                <div>
                  <h3 className="chart-title">{t('reports.ironMg')}</h3>
                  <LineChart ariaLabel={t('reports.ironMg')} unit="mg" digits={1} height={180}
                    formatX={(x) => formatShortDate(new Date(x).toISOString())}
                    data={weeksWithMeals.map((w) => ({
                      x: w.start.getTime(), y: avg(w.meals, (m) => m.totals.iron),
                      label: t('reports.weekOf', { date: formatShortDate(w.start.toISOString()) }), detail: t('reports.meals', { n: w.meals.length }),
                    }))} />
                </div>
              </div>
              <details className="data-table">
                <summary>{t('reports.showTable')}</summary>
                <div className="table-wrap">
                  <table className="table table-compact">
                    <thead>
                      <tr>
                        <th scope="col">{t('reports.colWeek')}</th>
                        <th scope="col" className="num">{t('reports.colMeals')}</th>
                        <th scope="col" className="num">{t('reports.colKcal')}</th>
                        <th scope="col" className="num">{t('reports.proteinG')}</th>
                        <th scope="col" className="num">{t('reports.ironMg')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {weeksWithMeals.map((w) => (
                        <tr key={w.start.toISOString()}>
                          <td>{t('reports.weekOf', { date: formatDate(w.start.toISOString()) })}</td>
                          <td className="num">{w.meals.length}</td>
                          <td className="num">{formatNumber(avg(w.meals, (m) => m.totals.kcal))}</td>
                          <td className="num">{formatNumber(avg(w.meals, (m) => m.totals.protein), 1)}</td>
                          <td className="num">{formatNumber(avg(w.meals, (m) => m.totals.iron), 1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </Card>

            <Card className="span-2">
              <CardHeader title={t('reports.frequentFoods')} />
              <BarList items={topFoods.map(([k, n]) => ({
                key: k,
                label: FOODS[k].localName,
                value: n,
                valueLabel: `${n}×`,
                icon: <FoodIllustration food={k} size={36} />,
              }))} />
            </Card>
          </div>

          <Alert kind="info" icon={<Info size={18} />}>{t('reports.note')}</Alert>
        </>
      )}
    </div>
  );
}
