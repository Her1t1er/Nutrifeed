import { useCallback, useEffect, useState } from 'react';
import { Baby, ClipboardList, Cpu, Info, Users } from 'lucide-react';
import { PageHeader } from '../../components/layout/PageHeader';
import { Card, CardHeader } from '../../components/ui/Card';
import { StatCard } from '../../components/ui/StatCard';
import { Alert, EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { BarList } from '../../components/charts/BarList';
import { FoodIllustration } from '../../components/food/FoodIllustration';
import { adminService, type ActiveModelStatus, type PlatformSummary } from '../../api/admin';
import { useI18n } from '../../i18n/I18nContext';
import type { TranslationKey } from '../../i18n/en';
import type { AccountRole, NutritionCategory } from '../../types';

const ROLES: AccountRole[] = ['parent', 'teacher', 'chw', 'admin'];
const MEAL_STATUSES = ['completed', 'awaiting_portions', 'awaiting_confirmation', 'processing', 'uploaded', 'failed'] as const;
const CATEGORIES: NutritionCategory[] = ['balanced', 'needs_improvement', 'limited', 'not_applicable'];
const CONSENTS = ['granted', 'declined', 'withdrawn'] as const;

export function AdminOverviewPage() {
  const { t, formatNumber } = useI18n();
  const [summary, setSummary] = useState<PlatformSummary | null>(null);
  const [model, setModel] = useState<ActiveModelStatus | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    setFailed(false);
    setSummary(null);
    try {
      const [s, m] = await Promise.all([adminService.summary(), adminService.activeModel()]);
      setSummary(s);
      setModel(m);
    } catch {
      setFailed(true);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const header = <PageHeader title={t('admin.overview.title')} subtitle={t('admin.overview.subtitle')} />;
  if (failed) {
    return <div className="page">{header}<ErrorState title={t('error.generic')} onRetry={load} retryLabel={t('common.retry')} /></div>;
  }
  if (!summary || !model) {
    return (
      <div className="page">
        {header}
        <section className="stat-grid">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={104} radius={20} />)}</section>
        <div className="report-grid">{[0, 1, 2, 3].map((i) => <Skeleton key={i} height={240} radius={20} />)}</div>
      </div>
    );
  }

  const s = summary;
  const count = (n: number) => formatNumber(n);
  const bars = <K extends string>(keys: readonly K[], values: Partial<Record<K, number>>, label: (k: K) => TranslationKey) =>
    keys.map((k) => ({ key: k, label: t(label(k)), value: values[k] ?? 0, valueLabel: count(values[k] ?? 0) }));
  const categoryTotal = CATEGORIES.reduce((sum, c) => sum + (s.category_distribution[c] ?? 0), 0);
  const consentTotal = CONSENTS.reduce((sum, c) => sum + (s.training_consents[c] ?? 0), 0);
  const ai = s.recognition_corrections;

  return (
    <div className="page">
      {header}

      <section className="stat-grid">
        <StatCard icon={<Users size={24} />} label={t('admin.kpi.users')} value={count(s.registered_users)} />
        <StatCard icon={<Baby size={24} />} label={t('admin.kpi.children')} value={count(s.child_profiles)} tone="blue" />
        <StatCard icon={<ClipboardList size={24} />} label={t('admin.kpi.meals')} value={count(s.meal_analyses)} tone="orange"
          sub={t('admin.kpi.mealsCompleted', { n: count(s.meals_by_status.completed ?? 0) })} />
        <StatCard icon={<Cpu size={24} />} label={t('admin.kpi.recognition')} tone="neutral"
          value={t(model.available ? (model.is_mock ? 'admin.model.mock' : 'admin.model.on') : 'admin.model.off')}
          sub={model.available ? model.model_version ?? undefined : t('admin.model.offHint')} />
      </section>

      <div className="report-grid">
        <Card>
          <CardHeader title={t('admin.usersByRole')} subtitle={t('admin.usersByRoleSub')} />
          <BarList items={bars(ROLES, s.users_by_role, (r) => `auth.role.${r}`)} />
        </Card>

        <Card>
          <CardHeader title={t('admin.mealsByStatus')} />
          {s.meal_analyses === 0
            ? <EmptyState title={t('admin.noMeals')} />
            : <BarList items={bars(MEAL_STATUSES, s.meals_by_status, (k) => `admin.status.${k}`)} />}
        </Card>

        <Card>
          <CardHeader title={t('admin.categories')} subtitle={t('admin.categoriesSub')} />
          {categoryTotal === 0
            ? <EmptyState title={t('admin.noCategories')} />
            : <BarList items={bars(CATEGORIES, s.category_distribution, (c) => `category.${c}`)} />}
        </Card>

        <Card>
          <CardHeader title={t('admin.consents')} subtitle={t('admin.consentsSub')} />
          {consentTotal === 0
            ? <EmptyState title={t('admin.noConsents')} />
            : <BarList items={bars(CONSENTS, s.training_consents, (c) => `admin.consent.${c}`)} />}
        </Card>

        <Card className="span-2">
          <CardHeader title={t('admin.topFoods')} subtitle={t('admin.topFoodsSub')} />
          {s.most_confirmed_foods.length === 0
            ? <EmptyState title={t('admin.noFoods')} />
            : <BarList items={s.most_confirmed_foods.map((f) => ({
                key: f.code, label: f.name_en, value: f.count, valueLabel: `${count(f.count)}×`,
                icon: <FoodIllustration food={f.code} size={36} />,
              }))} />}
        </Card>

        <Card className="span-2">
          <CardHeader title={t('admin.ai')} subtitle={t('admin.aiSub')} />
          {model.message && <Alert kind="info" icon={<Info size={18} />}>{model.message}</Alert>}
          {ai.meals_with_ai_suggestions === 0 ? (
            <p className="muted">{t('admin.aiNone')}</p>
          ) : (
            <BarList items={[
              { key: 'top1', label: t('admin.ai.top1'), value: ai.top1_confirmed ?? 0, valueLabel: count(ai.top1_confirmed ?? 0) },
              { key: 'other', label: t('admin.ai.other'), value: ai.other_suggestion_confirmed ?? 0, valueLabel: count(ai.other_suggestion_confirmed ?? 0) },
              { key: 'none', label: t('admin.ai.none'), value: ai.no_suggestion_confirmed ?? 0, valueLabel: count(ai.no_suggestion_confirmed ?? 0) },
            ]} />
          )}
          {ai.top1_acceptance_rate !== null && (
            <p className="muted">{t('admin.ai.rate', { pct: Math.round(ai.top1_acceptance_rate * 100) })}</p>
          )}
        </Card>
      </div>

      <Alert kind="info" icon={<Info size={18} />}>{t('admin.privacyNote')}</Alert>
    </div>
  );
}
