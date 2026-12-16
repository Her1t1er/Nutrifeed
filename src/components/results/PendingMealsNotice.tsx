import { Clock } from 'lucide-react';
import { Alert } from '../ui/States';
import { ButtonLink } from '../ui/Button';
import { useData } from '../../context/DataContext';
import { useI18n } from '../../i18n/I18nContext';

/** API mode: meals that were uploaded but whose foods/portions the user has not confirmed yet. */
export function PendingMealsNotice() {
  const { t, formatDate } = useI18n();
  const { pendingMeals } = useData();
  if (pendingMeals.length === 0) return null;
  return (
    <Alert kind="warning" icon={<Clock size={18} />}>
      <strong>{t('pending.title')}</strong>
      <p>{t('pending.body')}</p>
      <ul className="pending-list">
        {pendingMeals.slice(0, 5).map((m) => (
          <li key={m.id}>
            <span>{m.childName} · {t(`meal.${m.mealType}`)} · {formatDate(m.createdAt, true)}</span>
            <ButtonLink to={`/app/meals/${m.id}`} size="sm" variant="secondary">{t('pending.continue')}</ButtonLink>
          </li>
        ))}
      </ul>
    </Alert>
  );
}
