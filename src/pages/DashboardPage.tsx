import { Link } from 'react-router-dom';
import { averageNutrient } from '../utils/nutrition';
import { Camera, ClipboardList, Flame, Lightbulb, ShieldCheck, CalendarDays, Plus, ChevronRight } from 'lucide-react';
import { PageHeader } from '../components/layout/PageHeader';
import { ButtonLink } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { StatCard } from '../components/ui/StatCard';
import { EmptyState, ErrorState, Skeleton } from '../components/ui/States';
import { Meter } from '../components/ui/Meter';
import { CategoryBadge } from '../components/ui/Badges';
import { MealListItem } from '../components/MealListItem';
import { useI18n } from '../i18n/I18nContext';
import { useAuth } from '../context/AuthContext';
import { useData } from '../context/DataContext';
import { ageInMonths } from '../utils/age';

export function DashboardPage() {
  const { t, formatAge, formatDate, formatNumber } = useI18n();
  const { user } = useAuth();
  const { status, meals, children, reload } = useData();

  const firstName = user?.name.split(' ')[0] ?? '';
  const weekAgo = Date.now() - 7 * 864e5;
  const thisWeek = meals.filter((m) => new Date(m.createdAt).getTime() >= weekAgo).length;
  const balanced = meals.filter((m) => m.category === 'balanced').length;
  const balancedPct = meals.length ? Math.round((balanced / meals.length) * 100) : 0;
  const avgKcal = Math.round(averageNutrient(meals, 'kcal'));

  return (
    <div className="page">
      <PageHeader
        title={t('dash.greeting', { name: firstName })}
        subtitle={t('dash.subtitle')}
        actions={<ButtonLink to="/app/analyze" size="lg" icon={<Camera size={22} aria-hidden />}>{t('dash.analyzeNew')}</ButtonLink>}
      />

      {status === 'error' ? (
        <ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} />
      ) : (
        <>
          <section className="stat-grid" aria-label="Summary">
            {status !== 'ready' ? [0, 1, 2, 3].map((i) => <div key={i} className="card stat-card"><Skeleton height={48} width={48} radius={14} /><div style={{ flex: 1 }}><Skeleton width="60%" /><br /><Skeleton height={28} width="40%" /></div></div>) : <>
              <StatCard icon={<ClipboardList size={24} />} label={t('dash.statMeals')} value={formatNumber(meals.length)} />
              <StatCard icon={<CalendarDays size={24} />} label={t('dash.statWeek')} value={formatNumber(thisWeek)} tone="blue" />
              <StatCard icon={<ShieldCheck size={24} />} label={t('dash.statBalanced')} value={`${balancedPct}%`} sub={`${balanced} / ${meals.length}`} />
              <StatCard icon={<Flame size={24} />} label={t('dash.statAvgKcal')} value={`${formatNumber(avgKcal)} kcal`} tone="orange" />
            </>}
          </section>

          <div className="dash-grid">
            <Card>
              <CardHeader title={t('dash.recent')} action={meals.length > 0 && <Link to="/app/history" className="link-more">{t('common.viewAll')} <ChevronRight size={16} aria-hidden /></Link>} />
              {status !== 'ready' ? (
                <div className="stack">{[0, 1, 2].map((i) => <Skeleton key={i} height={72} radius={14} />)}</div>
              ) : meals.length === 0 ? (
                <EmptyState title={t('dash.emptyTitle')} body={t('dash.emptyBody')} icon={<Camera size={28} />}
                  action={<ButtonLink to="/app/analyze">{t('dash.analyzeNew')}</ButtonLink>} />
              ) : (
                <ul className="meal-list">{meals.slice(0, 5).map((m) => <MealListItem key={m.id} meal={m} />)}</ul>
              )}
            </Card>

            <div className="stack">
              <Card>
                <CardHeader title={t('dash.childrenOverview')} action={<Link to="/app/children" className="link-more">{t('nav.children')} <ChevronRight size={16} aria-hidden /></Link>} />
                {status !== 'ready' ? (
                  <div className="stack">{[0, 1].map((i) => <Skeleton key={i} height={88} radius={14} />)}</div>
                ) : children.length === 0 ? (
                  <EmptyState title={t('dash.addChildFirst')} body={t('dash.noChildrenBody')}
                    action={<ButtonLink to="/app/children?new=1" icon={<Plus size={18} aria-hidden />}>{t('children.add')}</ButtonLink>} />
                ) : (
                  <ul className="child-overview">
                    {children.map((c) => {
                      const cm = meals.filter((m) => m.childId === c.id);
                      const cb = cm.filter((m) => m.category === 'balanced').length;
                      const pct = cm.length ? Math.round((cb / cm.length) * 100) : 0;
                      const last = cm[0];
                      return (
                        <li key={c.id} className="child-overview-item">
                          <div className="child-overview-head">
                            <span className={`avatar avatar-${c.gender ?? 'none'}`} aria-hidden>{c.name[0]}</span>
                            <div>
                              <strong>{c.name}</strong>
                              <span className="muted">{formatAge(ageInMonths(c.birthDate))} · {t('dash.mealsCount', { n: cm.length })}</span>
                            </div>
                            <ButtonLink to={`/app/analyze?child=${c.id}`} size="sm" variant="secondary" icon={<Camera size={16} aria-hidden />} aria-label={`${t('children.analyzeFor')} – ${c.name}`}>
                              <span className="hide-xs">{t('nav.analyzeShort')}</span>
                            </ButtonLink>
                          </div>
                          {cm.length > 0 ? (
                            <>
                              <div className="child-overview-meter">
                                <Meter value={pct} label={t('dash.balancedShare', { p: pct })} />
                                <span className="meter-text">{t('dash.balancedShare', { p: pct })}</span>
                              </div>
                              <div className="child-overview-last">
                                <span className="muted">{t('dash.lastMeal', { date: formatDate(last.createdAt) })}</span>
                                <CategoryBadge category={last.category} size="sm" />
                              </div>
                            </>
                          ) : <p className="muted">{t('dash.noMealsYet')}</p>}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </Card>

              <Card className="tip-card">
                <CardHeader title={t('dash.tipTitle')} icon={<Lightbulb size={20} aria-hidden />} as="h3" />
                <p>{t('dash.tip')}</p>
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
