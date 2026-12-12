import type { Child, FoodKey, MealAnalysis, MealType, RecognizedFood } from '../types';
import { estimate } from '../utils/nutrition';
import { ageInMonths } from '../utils/age';

/** Sample records shown in demonstration mode. Clearly flagged with `isSample`. */

function isoDateYearsAgo(years: number, extraMonths = 0): string {
  const d = new Date();
  d.setMonth(d.getMonth() - Math.round(years * 12) - extraMonths);
  return d.toISOString().slice(0, 10);
}

export function sampleChildren(): Child[] {
  const now = new Date().toISOString();
  return [
    { id: 'child_keza', name: 'Keza Uwase', birthDate: isoDateYearsAgo(3, 2), gender: 'female', notes: 'No known allergies', createdAt: now },
    { id: 'child_ishimwe', name: 'Ishimwe Mugisha', birthDate: isoDateYearsAgo(6, 4), gender: 'male', notes: 'Primary 1 – Groupe Scolaire Kimisagara', createdAt: now },
    { id: 'child_gisa', name: 'Gisa Niyonsenga', birthDate: isoDateYearsAgo(1, 6), gender: 'male', createdAt: now },
  ];
}

type Spec = [childId: string, daysAgo: number, hour: number, meal: MealType, foods: [FoodKey, number, number][]];

const SPECS: Spec[] = [
  ['child_keza', 0, 12, 'lunch', [['ubugari', 0.94, 1], ['isombe', 0.88, 1], ['ibishyimbo', 0.81, 0.8]]],
  ['child_ishimwe', 1, 13, 'lunch', [['ibijumba', 0.91, 1.2], ['ibishyimbo', 0.86, 1]]],
  ['child_gisa', 1, 8, 'breakfast', [['amata', 0.79, 0.8], ['igitoki', 0.72, 0.6]]],
  ['child_keza', 2, 19, 'dinner', [['umuceri', 0.93, 1], ['ibishyimbo', 0.89, 1], ['dodo', 0.77, 1]]],
  ['child_ishimwe', 3, 12, 'lunch', [['ubugari', 0.95, 1.3]]],
  ['child_gisa', 4, 12, 'lunch', [['ibirayi', 0.84, 0.7], ['karoti', 0.74, 0.8], ['igi', 0.83, 1]]],
  ['child_keza', 6, 8, 'breakfast', [['ibijumba', 0.9, 1], ['amata', 0.82, 1]]],
  ['child_ishimwe', 8, 19, 'dinner', [['igitoki', 0.87, 1.2], ['ibishyimbo', 0.84, 1], ['avoka', 0.8, 1]]],
  ['child_keza', 10, 12, 'lunch', [['ubugari', 0.92, 1], ['sambaza', 0.76, 0.8], ['dodo', 0.81, 1]]],
  ['child_gisa', 12, 12, 'lunch', [['ibijumba', 0.88, 0.8], ['avoka', 0.79, 0.6]]],
  ['child_ishimwe', 15, 13, 'lunch', [['umuceri', 0.94, 1.4], ['ibishyimbo', 0.9, 1]]],
  ['child_keza', 17, 19, 'dinner', [['ibirayi', 0.86, 1], ['isombe', 0.83, 0.8]]],
  ['child_ishimwe', 20, 12, 'lunch', [['ubugari', 0.93, 1.2], ['isombe', 0.87, 1], ['sambaza', 0.71, 0.7]]],
  ['child_gisa', 23, 8, 'breakfast', [['amata', 0.8, 1], ['igi', 0.78, 0.6]]],
  ['child_keza', 26, 12, 'lunch', [['igitoki', 0.89, 1], ['ibishyimbo', 0.85, 0.8], ['karoti', 0.7, 0.6]]],
  ['child_ishimwe', 30, 12, 'lunch', [['ibijumba', 0.92, 1.3]]],
  ['child_keza', 38, 12, 'lunch', [['ubugari', 0.94, 1.1], ['ibishyimbo', 0.88, 1]]],
  ['child_ishimwe', 45, 19, 'dinner', [['umuceri', 0.9, 1.2], ['dodo', 0.8, 1], ['igi', 0.84, 1]]],
];

export function sampleMeals(children: Child[]): MealAnalysis[] {
  return SPECS.map(([childId, daysAgo, hour, mealType, items], i) => {
    const child = children.find((c) => c.id === childId)!;
    const date = new Date();
    date.setDate(date.getDate() - daysAgo);
    date.setHours(hour, 15, 0, 0);
    const foods: RecognizedFood[] = items.map(([key, confidence, servings]) => ({ key, confidence, servings }));
    const ageMonths = ageInMonths(child.birthDate, date);
    return {
      id: `meal_sample_${i + 1}`,
      childId,
      createdAt: date.toISOString(),
      mealType,
      foods,
      ...estimate(foods, ageMonths),
      childAgeMonths: ageMonths,
      source: 'demo',
      isSample: true,
    };
  });
}

/** Demo "recognition" scenarios returned when no AI backend is connected. */
export const DEMO_SCENARIOS: [FoodKey, number, number][][] = [
  [['ubugari', 0.93, 1], ['isombe', 0.87, 1], ['ibishyimbo', 0.82, 0.8]],
  [['ibijumba', 0.9, 1.2], ['ibishyimbo', 0.84, 1], ['dodo', 0.58, 0.8]],
  [['ubugari', 0.95, 1.2]],
  [['igitoki', 0.88, 1], ['ibishyimbo', 0.81, 1]],
  [['umuceri', 0.91, 1], ['sambaza', 0.64, 0.6], ['karoti', 0.73, 0.6]],
];
