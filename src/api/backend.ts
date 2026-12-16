/**
 * Shapes returned by the NutriFeed backend (`/api/v1`) and their mapping to the frontend's domain types.
 * Field names here follow the backend exactly; see backend/README.md and the OpenAPI docs at /docs.
 */
import { resolveApiUrl } from './http';
import type {
  AccountRole, Child, Gender, Lang, MealAnalysis, MealType, Nutrients, NutritionCategory, PendingMeal, Recommendation, User,
} from '../types';

/* ----------------------------------------------------------------- DTOs */

export interface UserDto {
  id: string; full_name: string; email: string; role: string; preferred_language: Lang;
}
export interface TokenDto {
  access_token: string; refresh_token: string; token_type: string; expires_in: number; user: UserDto;
}
export interface Page<T> { items: T[]; total: number; limit: number; offset: number }

export interface ChildDto {
  id: string; display_name: string; date_of_birth: string; gender: Gender | null; notes: string | null;
  is_owner: boolean; access_level: string; created_at: string;
}

export interface FoodDto {
  id: string; code: string; name_en: string; name_rw: string | null;
  category: { code: string; diversity_group: string } | null;
  standard_serving_g: number | null; portion_units: string[]; has_nutrition_data: boolean;
}

export interface PredictionDto {
  food_id: string | null; food_code: string | null; food_name: string | null; food_name_en: string | null;
  food_name_rw: string | null; confidence: number; rank: number; above_threshold: boolean;
}

export type PortionUnit = 'g' | 'ml' | 'serving' | 'household';

export interface ConfirmedFoodDto {
  id: string; food_id: string; food_code: string; name_en: string; name_rw: string | null; source: string;
  matched_prediction_rank: number | null;
  portion: { id: string; quantity: number; unit: PortionUnit; quantity_grams: number } | null;
}

export type NutrientKey =
  | 'energy_kcal' | 'protein_g' | 'carbohydrate_g' | 'fat_g' | 'fibre_g'
  | 'iron_mg' | 'zinc_mg' | 'calcium_mg' | 'vitamin_a_ug_rae' | 'vitamin_c_mg';
type Totals = Partial<Record<NutrientKey, number | null>>;

export interface RecognitionDto {
  meal_id: string; status: string; recognition_status: string; requires_confirmation: boolean;
  model_version: string | null; is_mock: boolean; notices: string[]; image_url: string | null;
  predictions: PredictionDto[];
}

export interface ConsentSummaryDto { status: 'not_asked' | 'granted' | 'declined' | 'withdrawn'; [k: string]: unknown }

export interface MealDetailDto {
  id: string; child_id: string; child_name: string; meal_type: MealType; meal_date: string; child_age_months: number;
  status: string; recognition_status: string; model_version: string | null; is_mock: boolean; image_url: string | null;
  predictions: PredictionDto[]; confirmed: boolean; confirmed_foods: ConfirmedFoodDto[];
  unsupported_foods: { name: string; note?: string | null }[];
  nutrition: { totals: Totals; limitations: string[]; is_complete: boolean } | null;
  classification: {
    category: string; category_name: string; explanation: string; strengths: string[]; gaps: string[];
    limitations: string[]; language: Lang;
  } | null;
  recommendations: {
    language: Lang; disclaimer: string;
    recommendations: { key: string; priority: Recommendation['priority']; title: string; body: string }[];
  } | null;
  consent: ConsentSummaryDto;
  created_at: string;
}

export interface MealSummaryDto {
  id: string; child_id: string; child_name: string; meal_type: MealType; meal_date: string; status: string;
  child_age_months: number; category: string | null; created_at: string; image_url: string | null;
  foods: { food_code: string; name_en: string; name_rw: string | null; quantity_grams: number | null }[];
  totals: Totals | null;
}

export interface ConsentTextDto { version: string; en: string; rw: string; review_status: string }
export interface ConsentDto { meal_id: string; status: ConsentSummaryDto['status'] }

/* -------------------------------------------------------------- Mapping */

const ROLES: AccountRole[] = ['parent', 'teacher', 'chw', 'admin'];

export function toUser(u: UserDto): User {
  return { id: u.id, name: u.full_name, contact: u.email, role: ROLES.includes(u.role as AccountRole) ? (u.role as AccountRole) : 'parent' };
}

export function toChild(c: ChildDto): Child {
  return {
    id: c.id, name: c.display_name, birthDate: c.date_of_birth, gender: c.gender ?? undefined,
    notes: c.notes ?? undefined, createdAt: c.created_at, isOwner: c.is_owner,
  };
}

export function fromChild(c: Pick<Child, 'name' | 'birthDate' | 'gender' | 'notes'>) {
  return { display_name: c.name, date_of_birth: c.birthDate, gender: c.gender ?? null, notes: c.notes ?? null };
}

const NUTRIENT_MAP: [keyof Nutrients, NutrientKey][] = [
  ['kcal', 'energy_kcal'], ['protein', 'protein_g'], ['carbs', 'carbohydrate_g'], ['fat', 'fat_g'],
  ['fiber', 'fibre_g'], ['iron', 'iron_mg'], ['zinc', 'zinc_mg'], ['calcium', 'calcium_mg'],
  ['vitaminA', 'vitamin_a_ug_rae'], ['vitaminC', 'vitamin_c_mg'],
];

/** Backend totals → Nutrients. `null` (not calculable) becomes 0 *and* is listed in `missing`, so it is shown as unavailable. */
function toTotals(t: Totals | null | undefined): { totals: Nutrients; missing: (keyof Nutrients)[] } {
  const totals = {} as Nutrients;
  const missing: (keyof Nutrients)[] = [];
  for (const [ours, theirs] of NUTRIENT_MAP) {
    const v = t?.[theirs];
    if (typeof v === 'number') totals[ours] = v;
    else { totals[ours] = 0; missing.push(ours); }
  }
  return { totals, missing };
}

const CATEGORIES: NutritionCategory[] = ['balanced', 'needs_improvement', 'limited', 'not_applicable'];
const toCategory = (c: string | null | undefined): NutritionCategory =>
  CATEGORIES.includes(c as NutritionCategory) ? (c as NutritionCategory) : 'not_applicable';

/** Completed meals carry nutrition and a rating; everything else is still waiting for the user. */
export const isCompleted = (status: string) => status === 'completed';

export function summaryToMeal(m: MealSummaryDto): MealAnalysis {
  const { totals, missing } = toTotals(m.totals);
  return {
    id: m.id, childId: m.child_id, createdAt: m.meal_date, mealType: m.meal_type,
    imageUrl: resolveApiUrl(m.image_url),
    foods: m.foods.map((f) => ({ key: f.food_code, confidence: null, servings: 1, grams: f.quantity_grams })),
    totals, missingNutrients: missing, category: toCategory(m.category), recommendations: [],
    childAgeMonths: m.child_age_months, source: 'api',
  };
}

export function summaryToPending(m: MealSummaryDto): PendingMeal {
  return { id: m.id, childId: m.child_id, childName: m.child_name, mealType: m.meal_type, createdAt: m.meal_date, status: m.status };
}

export function detailToMeal(d: MealDetailDto): MealAnalysis {
  const { totals, missing } = toTotals(d.nutrition?.totals);
  const ranked = new Map(d.predictions.map((p) => [p.rank, p.confidence]));
  const c = d.classification;
  const limitations = c?.limitations ?? d.nutrition?.limitations ?? [];
  return {
    id: d.id, childId: d.child_id, createdAt: d.meal_date, mealType: d.meal_type,
    imageUrl: resolveApiUrl(d.image_url),
    foods: d.confirmed_foods.map((f) => ({
      key: f.food_code,
      // Confidence is only shown for foods the user accepted from the AI suggestions.
      confidence: f.matched_prediction_rank != null ? ranked.get(f.matched_prediction_rank) ?? null : null,
      servings: 1,
      grams: f.portion?.quantity_grams ?? null,
    })),
    totals, missingNutrients: missing,
    category: toCategory(c?.category),
    recommendations: (d.recommendations?.recommendations ?? []).map((r) => ({ key: r.key, priority: r.priority, title: r.title, body: r.body })),
    childAgeMonths: d.child_age_months,
    source: 'api',
    insights: {
      lang: c?.language ?? d.recommendations?.language ?? 'en',
      explanation: c?.explanation,
      strengths: c?.strengths ?? [],
      gaps: c?.gaps ?? [],
      limitations,
      disclaimer: d.recommendations?.disclaimer,
      unsupportedFoods: d.unsupported_foods.map((u) => u.name),
      isMock: d.is_mock,
    },
  };
}
