import type { FoodKey } from '../../types';
import { foodInfo } from '../../data/foods';
import { FoodArt } from './FoodArt';

const TINT: Record<string, string> = {
  staple: '#fbf1df', protein: '#f8e6df', vegetable: '#e5f2e4', fruit: '#eef4dc', dairy: '#e9f0f5',
};

/** A food illustration on a soft tinted circle. Decorative unless `title` is given. */
export function FoodIllustration({ food, size = 56, title }: { food: FoodKey; size?: number; title?: string }) {
  const bg = TINT[foodInfo(food).group];
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role={title ? 'img' : undefined} aria-hidden={title ? undefined : true} className="food-illustration">
      {title && <title>{title}</title>}
      <circle cx="32" cy="32" r="32" fill={bg} />
      <FoodArt food={food} />
    </svg>
  );
}

const SLOTS: [number, number, number][][] = [
  [[50, 50, 0.95]],
  [[33, 46, 0.62], [64, 54, 0.62]],
  [[30, 38, 0.55], [62, 36, 0.55], [46, 64, 0.55]],
  [[28, 34, 0.48], [60, 30, 0.48], [26, 62, 0.48], [60, 62, 0.48]],
];

/** Illustrated plate showing up to four foods — used when no meal photo is available. */
export function MealPlate({ foods, size = 96, label }: { foods: FoodKey[]; size?: number; label?: string }) {
  const items = foods.slice(0, 4);
  const slots = SLOTS[Math.max(0, items.length - 1)];
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label={label} className="meal-plate">
      <rect width="100" height="100" fill="#f1f6f2" />
      <circle cx="50" cy="52" r="44" fill="#dfe7e1" />
      <circle cx="50" cy="50" r="44" fill="#ffffff" />
      <circle cx="50" cy="50" r="36" fill="#f8faf8" stroke="#e7ede9" />
      {items.map((f, i) => {
        const [x, y, s] = slots[i];
        return (
          <g key={`${f}-${i}`} transform={`translate(${x - 32 * s} ${y - 32 * s}) scale(${s})`}>
            <FoodArt food={f} />
          </g>
        );
      })}
    </svg>
  );
}
