import { Home } from 'lucide-react';
import { ButtonLink } from '../components/ui/Button';
import { MealPlate } from '../components/food/FoodIllustration';
import { useI18n } from '../i18n/I18nContext';

export function NotFoundPage() {
  const { t } = useI18n();
  return (
    <main id="main" className="not-found">
      <MealPlate foods={[]} size={160} />
      <h1>{t('notFound.title')}</h1>
      <p>{t('notFound.body')}</p>
      <ButtonLink to="/" icon={<Home size={20} aria-hidden />}>{t('notFound.home')}</ButtonLink>
    </main>
  );
}
