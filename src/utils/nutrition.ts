import { foodInfo } from '../data/foods';
import type {
  FoodGroup, Nutrients, NutritionCategory, RecognizedFood, Recommendation,
} from '../types';

/**
 * Rule-based nutrition estimation used by the frontend.
 * When the backend returns its own totals/category/recommendations, those take precedence.
 * Reference targets are approximate and intended for demonstration only.
 */

export const EMPTY_NUTRIENTS: Nutrients = {
  kcal: 0, protein: 0, carbs: 0, fat: 0, fiber: 0, iron: 0, vitaminA: 0, vitaminC: 0, calcium: 0, zinc: 0,
};

const round1 = (n: number) => Math.round(n * 10) / 10;

export function sumNutrients(foods: RecognizedFood[]): Nutrients {
  const total = { ...EMPTY_NUTRIENTS };
  for (const f of foods) {
    const per = foodInfo(f.key).perServing;
    (Object.keys(total) as (keyof Nutrients)[]).forEach((k) => {
      total[k] += per[k] * f.servings;
    });
  }
  (Object.keys(total) as (keyof Nutrients)[]).forEach((k) => {
    total[k] = k === 'kcal' ? Math.round(total[k]) : round1(total[k]);
  });
  return total;
}

/** Approximate daily needs by age band, used to derive a per-meal target (~30% of the day). */
interface DailyNeeds { kcal: number; protein: number; iron: number; vitaminA: number; vitaminC: number; calcium: number; zinc: number }

function dailyNeeds(ageMonths: number): DailyNeeds {
  if (ageMonths < 12) return { kcal: 700, protein: 11, iron: 11, vitaminA: 500, vitaminC: 50, calcium: 260, zinc: 3 };
  if (ageMonths < 24) return { kcal: 900, protein: 13, iron: 7, vitaminA: 300, vitaminC: 15, calcium: 700, zinc: 3 };
  if (ageMonths < 48) return { kcal: 1100, protein: 13, iron: 7, vitaminA: 300, vitaminC: 15, calcium: 700, zinc: 3 };
  if (ageMonths < 108) return { kcal: 1500, protein: 19, iron: 10, vitaminA: 400, vitaminC: 25, calcium: 1000, zinc: 5 };
  return { kcal: 2000, protein: 34, iron: 8, vitaminA: 600, vitaminC: 45, calcium: 1300, zinc: 8 };
}

export const MEAL_SHARE = 0.3;

export type MealTargets = DailyNeeds;

export function mealTargets(ageMonths: number): MealTargets {
  const d = dailyNeeds(ageMonths);
  const out = {} as MealTargets;
  (Object.keys(d) as (keyof DailyNeeds)[]).forEach((k) => { out[k] = d[k] * MEAL_SHARE; });
  return out;
}

export interface GroupCoverage { staple: boolean; protein: boolean; vegetablesFruit: boolean }

export function groupCoverage(foods: RecognizedFood[]): GroupCoverage {
  const groups = new Set<FoodGroup>(foods.map((f) => foodInfo(f.key).group));
  return {
    staple: groups.has('staple'),
    protein: groups.has('protein') || groups.has('dairy'),
    vegetablesFruit: groups.has('vegetable') || groups.has('fruit'),
  };
}

export function classifyMeal(foods: RecognizedFood[], totals: Nutrients, ageMonths: number): NutritionCategory {
  if (foods.length === 0) return 'limited';
  const cov = groupCoverage(foods);
  const groupsPresent = [cov.staple, cov.protein, cov.vegetablesFruit].filter(Boolean).length;
  const energyRatio = totals.kcal / mealTargets(ageMonths).kcal;
  if (groupsPresent === 3 && energyRatio >= 0.6) return 'balanced';
  if (groupsPresent >= 2 && energyRatio >= 0.4) return 'needs_improvement';
  return 'limited';
}

export function recommend(foods: RecognizedFood[], totals: Nutrients, ageMonths: number): Recommendation[] {
  const recs: Recommendation[] = [];
  const cov = groupCoverage(foods);
  const t = mealTargets(ageMonths);
  const groups = new Set(foods.map((f) => foodInfo(f.key).group));

  if (!cov.protein) recs.push({ key: 'addProtein', priority: 'high' });
  if (!cov.vegetablesFruit) recs.push({ key: 'addVegetables', priority: 'high' });
  if (totals.iron < t.iron * 0.5) recs.push({ key: 'addIron', priority: 'medium' });
  if (totals.vitaminA < t.vitaminA * 0.5) recs.push({ key: 'addVitaminA', priority: 'medium' });
  if (totals.kcal < t.kcal * 0.6) recs.push({ key: 'portionSmall', priority: 'medium' });
  if (totals.kcal > t.kcal * 1.8) recs.push({ key: 'portionLarge', priority: 'low' });
  if (ageMonths < 24 && totals.fat < 8) recs.push({ key: 'under2Energy', priority: 'medium' });
  if (recs.length === 0) {
    if (!groups.has('fruit')) recs.push({ key: 'addFruit', priority: 'low' });
    recs.push({ key: 'keepGoing', priority: 'low' });
  }
  return recs;
}

/** Full estimate for a list of recognized foods. */
export function estimate(foods: RecognizedFood[], ageMonths: number) {
  const totals = sumNutrients(foods);
  return {
    totals,
    category: classifyMeal(foods, totals, ageMonths),
    recommendations: recommend(foods, totals, ageMonths),
  };
}

/** False when the backend could not calculate this nutrient for the meal (it must not be counted as 0). */
export const hasNutrient = (m: { missingNutrients?: (keyof Nutrients)[] }, k: keyof Nutrients) => !m.missingNutrients?.includes(k);

/** Average of one nutrient over meals, skipping meals where it is unknown. */
export function averageNutrient(meals: { totals: Nutrients; missingNutrients?: (keyof Nutrients)[] }[], k: keyof Nutrients): number {
  const known = meals.filter((m) => hasNutrient(m, k));
  return known.length ? known.reduce((sum, m) => sum + m.totals[k], 0) / known.length : 0;
}
