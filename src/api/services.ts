/**
 * Service layer — the single place the UI talks to for data.
 *
 * Demo mode (no VITE_API_BASE_URL): data lives in localStorage and analysis returns
 * clearly-labelled demonstration results.
 * API mode: calls the backend endpoints documented in docs/API_CONTRACT.md.
 */
import { IS_DEMO_MODE } from './config';
import { ApiError, delay, http, tokenStore } from './http';
import { readJSON, uid, writeJSON } from './localStore';
import { DEMO_SCENARIOS, sampleChildren, sampleMeals } from '../data/sampleData';
import { estimate } from '../utils/nutrition';
import { ageInMonths } from '../utils/age';
import type {
  AnalysisDraft, Child, MealAnalysis, MealType, RecognizedFood, User, UserRole,
} from '../types';

const K = {
  user: 'nutrifeed.user',
  children: 'nutrifeed.children',
  meals: 'nutrifeed.meals',
  seeded: 'nutrifeed.seeded',
};

function ensureSeed() {
  if (readJSON<boolean>(K.seeded, false)) return;
  const children = sampleChildren();
  writeJSON(K.children, children);
  writeJSON(K.meals, sampleMeals(children));
  writeJSON(K.seeded, true);
}

/* ------------------------------------------------------------------ Auth */

export interface LoginInput { contact: string; password: string }
export interface RegisterInput { name: string; contact: string; role: UserRole; password: string }

export const authService = {
  current(): User | null {
    return readJSON<User | null>(K.user, null);
  },
  async login(input: LoginInput): Promise<User> {
    if (IS_DEMO_MODE) {
      await delay(600);
      const existing = readJSON<User | null>(K.user + '.registered', null);
      const user: User = existing && existing.contact === input.contact
        ? existing
        : { id: 'user_demo', name: 'Demo User', contact: input.contact, role: 'parent' };
      ensureSeed();
      writeJSON(K.user, user);
      return user;
    }
    const res = await http<{ token: string; user: User }>('/auth/login', { method: 'POST', json: input });
    tokenStore.set(res.token);
    writeJSON(K.user, res.user);
    return res.user;
  },
  async register(input: RegisterInput): Promise<User> {
    if (IS_DEMO_MODE) {
      await delay(700);
      const user: User = { id: uid('user'), name: input.name, contact: input.contact, role: input.role };
      writeJSON(K.user + '.registered', user);
      ensureSeed();
      writeJSON(K.user, user);
      return user;
    }
    const res = await http<{ token: string; user: User }>('/auth/register', { method: 'POST', json: input });
    tokenStore.set(res.token);
    writeJSON(K.user, res.user);
    return res.user;
  },
  logout() {
    tokenStore.clear();
    try { localStorage.removeItem(K.user); } catch { /* ignore */ }
  },
};

/* -------------------------------------------------------------- Children */

export type ChildInput = Omit<Child, 'id' | 'createdAt'>;

export const childService = {
  async list(): Promise<Child[]> {
    if (IS_DEMO_MODE) { await delay(250); ensureSeed(); return readJSON<Child[]>(K.children, []); }
    return http<Child[]>('/children');
  },
  async create(input: ChildInput): Promise<Child> {
    if (IS_DEMO_MODE) {
      await delay(400);
      const child: Child = { ...input, id: uid('child'), createdAt: new Date().toISOString() };
      writeJSON(K.children, [...readJSON<Child[]>(K.children, []), child]);
      return child;
    }
    return http<Child>('/children', { method: 'POST', json: input });
  },
  async update(id: string, input: ChildInput): Promise<Child> {
    if (IS_DEMO_MODE) {
      await delay(400);
      const all = readJSON<Child[]>(K.children, []);
      const idx = all.findIndex((c) => c.id === id);
      if (idx < 0) throw new ApiError('notFound', 404);
      all[idx] = { ...all[idx], ...input };
      writeJSON(K.children, all);
      return all[idx];
    }
    return http<Child>(`/children/${id}`, { method: 'PUT', json: input });
  },
  async remove(id: string): Promise<void> {
    if (IS_DEMO_MODE) {
      await delay(300);
      writeJSON(K.children, readJSON<Child[]>(K.children, []).filter((c) => c.id !== id));
      writeJSON(K.meals, readJSON<MealAnalysis[]>(K.meals, []).filter((m) => m.childId !== id));
      return;
    }
    await http<void>(`/children/${id}`, { method: 'DELETE' });
  },
};

/* ----------------------------------------------------------------- Meals */

export const mealService = {
  async list(): Promise<MealAnalysis[]> {
    if (IS_DEMO_MODE) {
      await delay(300);
      ensureSeed();
      return readJSON<MealAnalysis[]>(K.meals, []).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    }
    return http<MealAnalysis[]>('/meals');
  },
  async get(id: string): Promise<MealAnalysis> {
    if (IS_DEMO_MODE) {
      await delay(200);
      const meal = readJSON<MealAnalysis[]>(K.meals, []).find((m) => m.id === id);
      if (!meal) throw new ApiError('notFound', 404);
      return meal;
    }
    return http<MealAnalysis>(`/meals/${id}`);
  },
  /** Saves an analysis. Returns the saved record and whether the photo could be stored. */
  async save(draft: AnalysisDraft): Promise<{ meal: MealAnalysis; imageDropped: boolean }> {
    if (IS_DEMO_MODE) {
      await delay(500);
      const meal: MealAnalysis = { ...draft, id: uid('meal') };
      const all = readJSON<MealAnalysis[]>(K.meals, []);
      if (writeJSON(K.meals, [meal, ...all])) return { meal, imageDropped: false };
      // Storage full: keep the record but drop the photo.
      const slim = { ...meal, imageUrl: undefined };
      if (writeJSON(K.meals, [slim, ...all])) return { meal: slim, imageDropped: true };
      throw new ApiError('storageFull');
    }
    const meal = await http<MealAnalysis>('/meals', { method: 'POST', json: draft });
    return { meal, imageDropped: false };
  },
  async remove(id: string): Promise<void> {
    if (IS_DEMO_MODE) {
      await delay(250);
      writeJSON(K.meals, readJSON<MealAnalysis[]>(K.meals, []).filter((m) => m.id !== id));
      return;
    }
    await http<void>(`/meals/${id}`, { method: 'DELETE' });
  },
};

/* -------------------------------------------------------------- Analysis */

interface ApiAnalyzeResponse {
  foods: RecognizedFood[];
  imageUrl?: string;
  // Optional — if the backend computes these, they override the frontend estimate.
  totals?: MealAnalysis['totals'];
  category?: MealAnalysis['category'];
  recommendations?: MealAnalysis['recommendations'];
}

export interface AnalyzeInput { image: File; previewUrl: string; child: Child; mealType: MealType }

export const analysisService = {
  async analyze({ image, previewUrl, child, mealType }: AnalyzeInput): Promise<AnalysisDraft> {
    const now = new Date();
    const childAgeMonths = ageInMonths(child.birthDate, now);
    let foods: RecognizedFood[];
    let override: Partial<ApiAnalyzeResponse> = {};
    let imageUrl = previewUrl;

    if (IS_DEMO_MODE) {
      // NOT a real AI analysis: picks one of a few fixed demonstration scenarios.
      await delay(2400);
      const pick = (image.size + image.name.length) % DEMO_SCENARIOS.length;
      foods = DEMO_SCENARIOS[pick].map(([key, confidence, servings]) => ({ key, confidence, servings }));
    } else {
      const form = new FormData();
      form.append('image', image);
      form.append('childId', child.id);
      form.append('childAgeMonths', String(childAgeMonths));
      form.append('mealType', mealType);
      const res = await http<ApiAnalyzeResponse>('/meals/analyze', { method: 'POST', body: form });
      foods = res.foods;
      override = res;
      if (res.imageUrl) imageUrl = res.imageUrl;
    }

    if (foods.length === 0) throw new ApiError('noFood', 422, 'noFood');
    const est = estimate(foods, childAgeMonths);
    return {
      childId: child.id,
      createdAt: now.toISOString(),
      mealType,
      imageUrl,
      foods,
      totals: override.totals ?? est.totals,
      category: override.category ?? est.category,
      recommendations: override.recommendations ?? est.recommendations,
      childAgeMonths,
      source: IS_DEMO_MODE ? 'demo' : 'api',
    };
  },
};
