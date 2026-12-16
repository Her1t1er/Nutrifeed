import { hasNutrient } from '../utils/nutrition';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import type { MealAnalysis } from '../types';
import { foodInfo } from '../data/foods';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';
import { MealThumb } from './ui/MealThumb';
import { CategoryBadge, Badge } from './ui/Badges';

export function foodList(meal: Pick<MealAnalysis, 'foods'>) {
  return meal.foods.map((f) => foodInfo(f.key).localName).join(', ');
}

export function MealListItem({ meal, showChild = true }: { meal: MealAnalysis; showChild?: boolean }) {
  const { t, formatDate, formatNumber } = useI18n();
  const { childById } = useData();
  const child = childById(meal.childId);
  return (
    <li>
      <Link to={`/app/meals/${meal.id}`} className="meal-item">
        <MealThumb meal={meal} size={60} alt={foodList(meal)} />
        <div className="meal-item-body">
          <div className="meal-item-top">
            <strong className="meal-item-foods">{foodList(meal)}</strong>
          </div>
          <div className="meal-item-meta">
            {showChild && child && <span>{child.name}</span>}
            <span>{t(`meal.${meal.mealType}`)}</span>
            <span>{formatDate(meal.createdAt)}</span>
            {meal.isSample && <Badge>{t('common.sample')}</Badge>}
          </div>
          <div className="meal-item-bottom">
            <CategoryBadge category={meal.category} size="sm" />
            <span className="meal-item-kcal">{hasNutrient(meal, 'kcal') ? `${formatNumber(meal.totals.kcal)} kcal` : '—'}</span>
          </div>
        </div>
        <ChevronRight size={20} className="meal-item-chev" aria-hidden />
      </Link>
    </li>
  );
}
