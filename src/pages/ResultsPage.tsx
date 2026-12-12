import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Camera, History, Save, Trash2, CheckCircle2, Clock } from 'lucide-react';
import { ResultsView } from '../components/results/ResultsView';
import { PageHeader } from '../components/layout/PageHeader';
import { Button, ButtonLink } from '../components/ui/Button';
import { EmptyState, ErrorState } from '../components/ui/States';
import { PageLoader } from '../components/ui/Spinner';
import { ConfirmDialog } from '../components/ui/Modal';
import { Badge } from '../components/ui/Badges';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';
import { useToast } from '../context/ToastContext';
import { estimate } from '../utils/nutrition';
import { ApiError } from '../api/http';
import type { RecognizedFood } from '../types';

/** Results for a freshly analyzed (unsaved) meal. */
export function DraftResultsPage() {
  const { t } = useI18n();
  const { draft, setDraft, saveMeal, childById } = useData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);

  if (!draft) {
    return (
      <div className="page page-narrow">
        <EmptyState title={t('results.noDraft')} icon={<Camera size={28} />}
          action={<ButtonLink to="/app/analyze" icon={<Camera size={18} aria-hidden />}>{t('nav.analyze')}</ButtonLink>} />
      </div>
    );
  }

  const onFoodsChange = (foods: RecognizedFood[]) => {
    setDraft({ ...draft, foods, ...estimate(foods, draft.childAgeMonths) });
  };

  const save = async () => {
    setSaving(true);
    try {
      const { meal, imageDropped } = await saveMeal(draft);
      notify(imageDropped ? t('results.savedNoPhoto') : t('results.saved'), imageDropped ? 'info' : 'success');
      setDraft(null);
      navigate(`/app/meals/${meal.id}`, { replace: true });
    } catch (err) {
      notify(err instanceof ApiError && err.message === 'storageFull' ? t('error.storageFull') : t('error.generic'), 'error');
      setSaving(false);
    }
  };

  return (
    <div className="page">
      <PageHeader title={t('results.title')} />
      <ResultsView
        meal={draft}
        child={childById(draft.childId)}
        editable
        onFoodsChange={onFoodsChange}
        statusBadge={<Badge tone="orange"><Clock size={14} aria-hidden /> {t('results.unsaved')}</Badge>}
        actions={<>
          <Button size="lg" icon={<Save size={20} aria-hidden />} onClick={save} loading={saving} disabled={draft.foods.length === 0}>
            {saving ? t('common.saving') : t('results.save')}
          </Button>
          <ButtonLink to="/app/analyze" variant="secondary" size="lg" icon={<Camera size={20} aria-hidden />} onClick={() => setDraft(null)}>{t('results.analyzeAnother')}</ButtonLink>
        </>}
      />
    </div>
  );
}

/** Results for a saved meal record. */
export function SavedResultsPage() {
  const { id } = useParams();
  const { t } = useI18n();
  const { status, meals, childById, removeMeal, reload } = useData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [confirm, setConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (status === 'loading' || status === 'idle') return <PageLoader label={t('common.loading')} />;
  if (status === 'error') return <div className="page"><ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} /></div>;

  const meal = meals.find((m) => m.id === id);
  if (!meal) {
    return (
      <div className="page page-narrow">
        <ErrorState title={t('error.notFound')} />
        <div className="center"><ButtonLink to="/app/history" variant="secondary">{t('results.viewHistory')}</ButtonLink></div>
      </div>
    );
  }

  const doDelete = async () => {
    setDeleting(true);
    try {
      await removeMeal(meal.id);
      notify(t('results.deleted'));
      navigate('/app/history', { replace: true });
    } catch {
      notify(t('error.generic'), 'error');
      setDeleting(false);
      setConfirm(false);
    }
  };

  return (
    <div className="page">
      <PageHeader title={t('results.title')} />
      <ResultsView
        meal={meal}
        child={childById(meal.childId)}
        statusBadge={meal.isSample ? <Badge>{t('common.sample')}</Badge> : <Badge tone="green"><CheckCircle2 size={14} aria-hidden /> {t('results.savedBadge')}</Badge>}
        actions={<>
          <ButtonLink to="/app/analyze" size="lg" icon={<Camera size={20} aria-hidden />}>{t('results.analyzeAnother')}</ButtonLink>
          <ButtonLink to="/app/history" variant="secondary" size="lg" icon={<History size={20} aria-hidden />}>{t('results.viewHistory')}</ButtonLink>
          <Button variant="ghost" size="lg" icon={<Trash2 size={20} aria-hidden />} onClick={() => setConfirm(true)}>{t('results.delete')}</Button>
        </>}
      />
      <ConfirmDialog open={confirm} title={t('results.delete')} message={t('results.confirmDelete')}
        confirmLabel={t('common.delete')} cancelLabel={t('common.cancel')} loading={deleting}
        onConfirm={doDelete} onCancel={() => setConfirm(false)} />
    </div>
  );
}
