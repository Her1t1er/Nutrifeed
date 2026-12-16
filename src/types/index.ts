/** Shared domain types. These mirror the JSON contract expected from the backend API. */

export type Lang = 'en' | 'rw';

/** Roles people can choose when they register. */
export type UserRole = 'parent' | 'teacher' | 'chw';
/** Every role an account can have. Administrators are created on the server, never through registration. */
export type AccountRole = UserRole | 'admin';

export interface User {
  id: string;
  name: string;
  contact: string; // email or phone
  role: AccountRole;
}

export type Gender = 'female' | 'male';

export interface Child {
  id: string;
  name: string;
  birthDate: string; // ISO date (YYYY-MM-DD)
  gender?: Gender;
  /** Optional free-text notes, e.g. allergies or school/class. */
  notes?: string;
  createdAt: string;
  /** API mode: false when the child was shared with this user by someone else. */
  isOwner?: boolean;
}

/** Foods with built-in names and illustrations. The backend catalogue can add others (see `foodInfo`). */
export type KnownFoodKey =
  | 'ubugari'
  | 'isombe'
  | 'ibishyimbo'
  | 'ibijumba'
  | 'dodo'
  | 'avoka'
  | 'igitoki'
  | 'umuceri'
  | 'amata'
  | 'igi'
  | 'sambaza'
  | 'karoti'
  | 'ibirayi';

/** A food code: one of the known foods, or a code from the backend catalogue. */
export type FoodKey = KnownFoodKey | (string & {});

export type FoodGroup = 'staple' | 'protein' | 'vegetable' | 'fruit' | 'dairy';

export interface Nutrients {
  kcal: number;
  protein: number; // g
  carbs: number; // g
  fat: number; // g
  fiber: number; // g
  iron: number; // mg
  vitaminA: number; // µg RAE
  vitaminC: number; // mg
  calcium: number; // mg
  zinc: number; // mg
}

export interface FoodInfo {
  key: FoodKey;
  /** Backend catalogue id (API mode only). */
  id?: string;
  /** Name in Kinyarwanda (used as the primary display name). */
  localName: string;
  englishName: string;
  group: FoodGroup;
  servingGrams: number;
  /** Nutrients per one typical child serving (servingGrams). */
  perServing: Nutrients;
}

export interface RecognizedFood {
  key: FoodKey;
  /** Model confidence 0..1. `null` when added manually by the user. */
  confidence: number | null;
  /** Estimated portion in servings (1 = one typical child serving). */
  servings: number;
  /** API mode: the portion the user entered, converted to grams by the backend. */
  grams?: number | null;
}

/** `not_applicable` comes from the backend when the meal cannot be rated (e.g. missing nutrient data). */
export type NutritionCategory = 'balanced' | 'needs_improvement' | 'limited' | 'not_applicable';

export type RecommendationKey =
  | 'addProtein'
  | 'addVegetables'
  | 'addIron'
  | 'addVitaminA'
  | 'portionSmall'
  | 'portionLarge'
  | 'under2Energy'
  | 'addFruit'
  | 'keepGoing'
  | 'addPortionInfo'
  | 'talkToHealthWorker';

export interface Recommendation {
  key: RecommendationKey | (string & {});
  priority: 'high' | 'medium' | 'low';
  /** API mode: text from the backend, used when the app has no translation for `key`. */
  title?: string;
  body?: string;
}

export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack';

export type AnalysisSource = 'demo' | 'api';

export interface MealAnalysis {
  id: string;
  childId: string;
  createdAt: string; // ISO datetime
  mealType: MealType;
  /** Small, compressed data URL of the photo (demo storage) or a URL from the API. */
  imageUrl?: string;
  foods: RecognizedFood[];
  totals: Nutrients;
  category: NutritionCategory;
  recommendations: Recommendation[];
  /** Child age in months at the time of the meal (recommendations depend on it). */
  childAgeMonths: number;
  source: AnalysisSource;
  /** True for records that ship with the app as sample data. */
  isSample?: boolean;
  /** API mode: nutrients the backend could not calculate (shown as "not available", never as 0). */
  missingNutrients?: (keyof Nutrients)[];
  /** API mode: explanations from the backend, in the language they were requested in. */
  insights?: MealInsights;
}

export interface MealInsights {
  lang: Lang;
  explanation?: string;
  strengths: string[];
  gaps: string[];
  limitations: string[];
  disclaimer?: string;
  /** Foods the user said were on the plate but are not in the catalogue (not counted in nutrients). */
  unsupportedFoods: string[];
  /** The photo was "recognised" by the mock model — predictions were not real. */
  isMock: boolean;
}

/** API mode: a meal whose foods or portions have not been confirmed yet (no nutrition, no rating). */
export interface PendingMeal {
  id: string;
  childId: string;
  childName: string;
  mealType: MealType;
  createdAt: string;
  status: string;
}

/** An analysis that has been produced but not saved yet. */
export type AnalysisDraft = Omit<MealAnalysis, 'id'> & { id?: undefined };
