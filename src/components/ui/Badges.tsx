import { CheckCircle2, AlertTriangle, XCircle, MinusCircle } from 'lucide-react';
import type { NutritionCategory } from '../../types';
import { useI18n } from '../../i18n/I18nContext';

const ICONS = { balanced: CheckCircle2, needs_improvement: AlertTriangle, limited: XCircle, not_applicable: MinusCircle };

/** Nutrition category: always icon + text + colour, never colour alone. */
export function CategoryBadge({ category, size = 'md' }: { category: NutritionCategory; size?: 'sm' | 'md' | 'lg' }) {
  const { t } = useI18n();
  const Icon = ICONS[category];
  return (
    <span className={`cat-badge cat-${category} cat-${size}`}>
      <Icon size={size === 'lg' ? 22 : size === 'sm' ? 14 : 16} aria-hidden />
      {t(`category.${category}`)}
    </span>
  );
}

export function Badge({ children, tone = 'neutral' }: { children: React.ReactNode; tone?: 'neutral' | 'green' | 'orange' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export { ICONS as CATEGORY_ICONS };
