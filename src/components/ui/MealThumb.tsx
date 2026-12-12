import type { MealAnalysis } from '../../types';
import { MealPlate } from '../food/FoodIllustration';

/** Meal photo if available, otherwise an illustrated plate of the recognised foods. */
export function MealThumb({ meal, size = 64, alt }: { meal: Pick<MealAnalysis, 'imageUrl' | 'foods'>; size?: number; alt: string }) {
  return (
    <div className="meal-thumb" style={{ width: size, height: size }}>
      {meal.imageUrl
        ? <img src={meal.imageUrl} alt={alt} width={size} height={size} />
        : <MealPlate foods={meal.foods.map((f) => f.key)} size={size} label={alt} />}
    </div>
  );
}
