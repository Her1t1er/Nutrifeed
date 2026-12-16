import { useState } from 'react';
import type { MealAnalysis } from '../../types';
import { MealPlate } from '../food/FoodIllustration';

/** Meal photo if available, otherwise an illustrated plate of the recognised foods. */
export function MealThumb({ meal, size = 64, alt }: { meal: Pick<MealAnalysis, 'imageUrl' | 'foods'>; size?: number; alt: string }) {
  // Photo links from the server expire after a few minutes; fall back to the illustration instead of a broken image.
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const showPhoto = meal.imageUrl && meal.imageUrl !== failedUrl;
  return (
    <div className="meal-thumb" style={{ width: size, height: size }}>
      {showPhoto
        ? <img src={meal.imageUrl} alt={alt} width={size} height={size} onError={() => setFailedUrl(meal.imageUrl ?? null)} />
        : <MealPlate foods={meal.foods.map((f) => f.key)} size={size} label={alt} />}
    </div>
  );
}
