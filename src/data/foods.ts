import type { FoodGroup, FoodInfo, FoodKey, KnownFoodKey } from '../types';

/**
 * Reference nutrient values per typical child serving.
 *
 * IMPORTANT: These are approximate values compiled from general food composition
 * tables for demonstration purposes. They must be reviewed by a nutrition expert
 * and replaced with values from the backend / Rwanda food composition data before use.
 */
export const FOODS: Record<KnownFoodKey, FoodInfo> = {
  ubugari: {
    key: 'ubugari', localName: 'Ubugari', englishName: 'Cassava/maize stiff porridge', group: 'staple', servingGrams: 150,
    perServing: { kcal: 240, protein: 1.5, carbs: 58, fat: 0.4, fiber: 2, iron: 0.5, vitaminA: 0, vitaminC: 4, calcium: 25, zinc: 0.3 },
  },
  isombe: {
    key: 'isombe', localName: 'Isombe', englishName: 'Cassava leaves', group: 'vegetable', servingGrams: 100,
    perServing: { kcal: 150, protein: 5, carbs: 9, fat: 11, fiber: 4, iron: 3.5, vitaminA: 280, vitaminC: 30, calcium: 120, zinc: 0.8 },
  },
  ibishyimbo: {
    key: 'ibishyimbo', localName: 'Ibishyimbo', englishName: 'Beans', group: 'protein', servingGrams: 100,
    perServing: { kcal: 130, protein: 8.5, carbs: 23, fat: 0.6, fiber: 7, iron: 2.4, vitaminA: 0, vitaminC: 1, calcium: 40, zinc: 1 },
  },
  ibijumba: {
    key: 'ibijumba', localName: 'Ibijumba', englishName: 'Sweet potato', group: 'staple', servingGrams: 120,
    perServing: { kcal: 105, protein: 2, carbs: 24, fat: 0.2, fiber: 3.5, iron: 0.8, vitaminA: 400, vitaminC: 15, calcium: 30, zinc: 0.3 },
  },
  dodo: {
    key: 'dodo', localName: 'Dodo', englishName: 'Amaranth leaves', group: 'vegetable', servingGrams: 80,
    perServing: { kcal: 20, protein: 2.2, carbs: 3.5, fat: 0.2, fiber: 2, iron: 1.8, vitaminA: 150, vitaminC: 33, calcium: 170, zinc: 0.7 },
  },
  avoka: {
    key: 'avoka', localName: 'Avoka', englishName: 'Avocado', group: 'fruit', servingGrams: 50,
    perServing: { kcal: 80, protein: 1, carbs: 4.3, fat: 7.3, fiber: 3.4, iron: 0.3, vitaminA: 4, vitaminC: 5, calcium: 6, zinc: 0.3 },
  },
  igitoki: {
    key: 'igitoki', localName: 'Igitoki', englishName: 'Cooked green banana', group: 'staple', servingGrams: 150,
    perServing: { kcal: 180, protein: 1.8, carbs: 46, fat: 0.3, fiber: 3, iron: 0.8, vitaminA: 30, vitaminC: 12, calcium: 5, zinc: 0.2 },
  },
  umuceri: {
    key: 'umuceri', localName: 'Umuceri', englishName: 'Rice', group: 'staple', servingGrams: 120,
    perServing: { kcal: 156, protein: 3.2, carbs: 34, fat: 0.4, fiber: 0.5, iron: 0.2, vitaminA: 0, vitaminC: 0, calcium: 12, zinc: 0.6 },
  },
  amata: {
    key: 'amata', localName: 'Amata', englishName: 'Milk', group: 'dairy', servingGrams: 200,
    perServing: { kcal: 128, protein: 6.6, carbs: 9.6, fat: 7, fiber: 0, iron: 0.1, vitaminA: 90, vitaminC: 0, calcium: 240, zinc: 0.8 },
  },
  igi: {
    key: 'igi', localName: 'Igi', englishName: 'Egg', group: 'protein', servingGrams: 50,
    perServing: { kcal: 72, protein: 6.3, carbs: 0.4, fat: 4.8, fiber: 0, iron: 0.9, vitaminA: 80, vitaminC: 0, calcium: 28, zinc: 0.65 },
  },
  sambaza: {
    key: 'sambaza', localName: 'Sambaza', englishName: 'Small dried fish', group: 'protein', servingGrams: 30,
    perServing: { kcal: 100, protein: 18, carbs: 0, fat: 3, fiber: 0, iron: 2, vitaminA: 20, vitaminC: 0, calcium: 450, zinc: 1.2 },
  },
  karoti: {
    key: 'karoti', localName: 'Karoti', englishName: 'Carrots', group: 'vegetable', servingGrams: 50,
    perServing: { kcal: 20, protein: 0.5, carbs: 4.8, fat: 0.1, fiber: 1.4, iron: 0.2, vitaminA: 420, vitaminC: 3, calcium: 17, zinc: 0.1 },
  },
  ibirayi: {
    key: 'ibirayi', localName: 'Ibirayi', englishName: 'Irish potatoes', group: 'staple', servingGrams: 150,
    perServing: { kcal: 130, protein: 2.8, carbs: 30, fat: 0.2, fiber: 2.6, iron: 0.5, vitaminA: 0, vitaminC: 12, calcium: 10, zinc: 0.4 },
  },
};

export const FOOD_KEYS = Object.keys(FOODS) as KnownFoodKey[];

/** API mode: the backend food catalogue (names and ids), keyed by food code. */
const catalogue = new Map<string, FoodInfo>();

export interface CatalogueEntry { id: string; code: string; nameEn: string; nameRw: string | null; group: string; servingGrams: number | null }

const GROUPS: FoodGroup[] = ['staple', 'protein', 'vegetable', 'fruit', 'dairy'];

/** Registers backend foods so names/groups come from the server. Nutrients are never taken from here. */
export function registerCatalogue(entries: CatalogueEntry[]) {
  for (const e of entries) {
    const known = (FOODS as Record<string, FoodInfo | undefined>)[e.code];
    catalogue.set(e.code, {
      key: e.code,
      id: e.id,
      localName: e.nameRw || e.nameEn,
      englishName: e.nameEn,
      group: GROUPS.includes(e.group as FoodGroup) ? (e.group as FoodGroup) : known?.group ?? 'staple',
      servingGrams: e.servingGrams ?? known?.servingGrams ?? 0,
      perServing: known?.perServing ?? { kcal: 0, protein: 0, carbs: 0, fat: 0, fiber: 0, iron: 0, vitaminA: 0, vitaminC: 0, calcium: 0, zinc: 0 },
    });
  }
}

/** Names and group of any food code: backend catalogue first, then built-in data, then a neutral fallback. */
export function foodInfo(key: FoodKey): FoodInfo {
  return catalogue.get(key)
    ?? (FOODS as Record<string, FoodInfo | undefined>)[key]
    ?? {
      key, localName: key, englishName: key, group: 'staple', servingGrams: 0,
      perServing: { kcal: 0, protein: 0, carbs: 0, fat: 0, fiber: 0, iron: 0, vitaminA: 0, vitaminC: 0, calcium: 0, zinc: 0 },
    };
}
