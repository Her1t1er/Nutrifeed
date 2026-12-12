/** Shared domain types. These mirror the JSON contract expected from the backend API. */

export type Lang = 'en' | 'rw';

export type UserRole = 'parent' | 'teacher' | 'chw';

export interface User {
  id: string;
  name: string;
  contact: string; // email or phone
  role: UserRole;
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
}

export type FoodKey =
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
}

export type NutritionCategory = 'balanced' | 'needs_improvement' | 'limited';

export type RecommendationKey =
  | 'addProtein'
  | 'addVegetables'
  | 'addIron'
  | 'addVitaminA'
  | 'portionSmall'
  | 'portionLarge'
  | 'under2Energy'
  | 'addFruit'
  | 'keepGoing';

export interface Recommendation {
  key: RecommendationKey;
  priority: 'high' | 'medium' | 'low';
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
}

/** An analysis that has been produced but not saved yet. */
export type AnalysisDraft = Omit<MealAnalysis, 'id'> & { id?: undefined };
