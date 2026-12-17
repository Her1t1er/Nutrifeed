/**
 * Service layer — the single place the UI talks to for data.
 *
 * Demo mode (no VITE_API_BASE_URL): data lives in localStorage and analysis returns
 * clearly-labelled demonstration results.
 * API mode: calls the NutriFeed backend (see docs/API_CONTRACT.md). The backend never computes nutrition
 * from AI guesses: the user confirms the foods and portions first (see `mealFlow`).
 */
import { IS_DEMO_MODE } from './config';
import { ApiError, delay, http, tokenStore } from './http';
import {
  detailToMeal, fromChild, isCompleted, summaryToMeal, summaryToPending, toChild, toUser,
  type ChildDto, type ConsentDto, type ConsentTextDto, type FoodDto, type MealDetailDto, type MealSummaryDto,
  type Page, type PortionUnit, type RecognitionDto, type TokenDto,
} from './backend';
import { registerCatalogue } from '../data/foods';
import { readJSON, uid, writeJSON } from './localStore';
import { DEMO_SCENARIOS, sampleChildren, sampleMeals } from '../data/sampleData';
import { estimate } from '../utils/nutrition';
import { ageInMonths } from '../utils/age';
import type {
  AnalysisDraft, Child, Lang, MealAnalysis, MealType, PendingMeal, RecognizedFood, User, UserRole,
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

/** `contact` is an email or phone number in demo mode; the backend accepts email only. */
export interface LoginInput { contact: string; password: string }
export interface RegisterInput { name: string; contact: string; role: UserRole; password: string; lang?: Lang }

function startSession(res: TokenDto): User {
  tokenStore.set(res.access_token, res.refresh_token);
  const user = toUser(res.user);
  writeJSON(K.user, user);
  return user;
}

export const authService = {
  current(): User | null {
    const user = readJSON<User | null>(K.user, null);
    // In API mode a user without a session token is not signed in.
    if (user && !IS_DEMO_MODE && !tokenStore.get() && !tokenStore.getRefresh()) return null;
    return user;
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
    const res = await http<TokenDto>('/auth/login', {
      method: 'POST', auth: false, json: { email: input.contact, password: input.password },
    });
    return startSession(res);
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
    const res = await http<TokenDto>('/auth/register', {
      method: 'POST', auth: false,
      json: { full_name: input.name, email: input.contact, password: input.password, role: input.role, preferred_language: input.lang ?? 'en' },
    });
    return startSession(res);
  },
  logout() {
    const refresh = tokenStore.getRefresh();
    if (!IS_DEMO_MODE && refresh) {
      // Revoke the refresh token on the server; the local session ends either way.
      void http('/auth/logout', { method: 'POST', json: { refresh_token: refresh, all_devices: false } }).catch(() => undefined);
    }
    tokenStore.clear();
    try { localStorage.removeItem(K.user); } catch { /* ignore */ }
  },
  /** Remembers the chosen language on the server (used for e-mails and default API texts). */
  async setLanguage(lang: Lang): Promise<void> {
    if (IS_DEMO_MODE || !tokenStore.get()) return;
    await http('/users/me', { method: 'PATCH', json: { preferred_language: lang } });
  },
};

/** Fetches every page of a paginated list endpoint. */
async function allPages<T>(path: string, limit = 100): Promise<T[]> {
  const out: T[] = [];
  const sep = path.includes('?') ? '&' : '?';
  for (let offset = 0; ; offset += limit) {
    const page = await http<Page<T>>(`${path}${sep}limit=${limit}&offset=${offset}`);
    out.push(...page.items);
    if (page.items.length < limit || out.length >= page.total) return out;
  }
}

/* -------------------------------------------------------------- Children */

export type ChildInput = Omit<Child, 'id' | 'createdAt' | 'isOwner'>;

export const childService = {
  async list(): Promise<Child[]> {
    if (IS_DEMO_MODE) { await delay(250); ensureSeed(); return readJSON<Child[]>(K.children, []); }
    return (await allPages<ChildDto>('/children')).map(toChild);
  },
  async create(input: ChildInput): Promise<Child> {
    if (IS_DEMO_MODE) {
      await delay(400);
      const child: Child = { ...input, id: uid('child'), createdAt: new Date().toISOString() };
      writeJSON(K.children, [...readJSON<Child[]>(K.children, []), child]);
      return child;
    }
    return toChild(await http<ChildDto>('/children', { method: 'POST', json: fromChild(input) }));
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
    return toChild(await http<ChildDto>(`/children/${id}`, { method: 'PUT', json: fromChild(input) }));
  },
  /** Deletes the child with all meal records and photos (the UI warns that this cannot be undone). */
  async remove(id: string): Promise<void> {
    if (IS_DEMO_MODE) {
      await delay(300);
      writeJSON(K.children, readJSON<Child[]>(K.children, []).filter((c) => c.id !== id));
      writeJSON(K.meals, readJSON<MealAnalysis[]>(K.meals, []).filter((m) => m.childId !== id));
      return;
    }
    await http<void>(`/children/${id}?permanent=true`, { method: 'DELETE' });
  },
};

/* ----------------------------------------------------------------- Meals */

export const mealService = {
  /** Completed meals (with nutrition and rating) and, in API mode, meals still waiting for confirmation. */
  async list(): Promise<{ meals: MealAnalysis[]; pending: PendingMeal[] }> {
    if (IS_DEMO_MODE) {
      await delay(300);
      ensureSeed();
      return { meals: readJSON<MealAnalysis[]>(K.meals, []).sort((a, b) => b.createdAt.localeCompare(a.createdAt)), pending: [] };
    }
    const rows = await allPages<MealSummaryDto>('/meals');
    return {
      meals: rows.filter((m) => isCompleted(m.status)).map(summaryToMeal),
      pending: rows.filter((m) => !isCompleted(m.status) && m.status !== 'failed').map(summaryToPending),
    };
  },
  async get(id: string): Promise<MealAnalysis> {
    if (IS_DEMO_MODE) {
      await delay(200);
      const meal = readJSON<MealAnalysis[]>(K.meals, []).find((m) => m.id === id);
      if (!meal) throw new ApiError('notFound', 404);
      return meal;
    }
    return detailToMeal(await mealFlow.detail(id, 'en'));
  },
  /** Demo mode only: stores an analysis in the browser. In API mode meals are saved by the backend as they are analyzed. */
  async save(draft: AnalysisDraft): Promise<{ meal: MealAnalysis; imageDropped: boolean }> {
    if (!IS_DEMO_MODE) throw new ApiError('Meals are saved by the server in API mode.');
    await delay(500);
    const meal: MealAnalysis = { ...draft, id: uid('meal') };
    const all = readJSON<MealAnalysis[]>(K.meals, []);
    if (writeJSON(K.meals, [meal, ...all])) return { meal, imageDropped: false };
    // Storage full: keep the record but drop the photo.
    const slim = { ...meal, imageUrl: undefined };
    if (writeJSON(K.meals, [slim, ...all])) return { meal: slim, imageDropped: true };
    throw new ApiError('storageFull');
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

/* ----------------------------------------------------- API meal workflow */

export interface PortionInput { foodId: string; quantity: number; unit: PortionUnit }
export interface ConfirmInput {
  foodIds: string[];
  unsupported: string[];
  portions: PortionInput[];
  /** true when the foods were confirmed before (corrections use PUT /confirmed-foods). */
  alreadyConfirmed: boolean;
}

let foodsCache: Promise<FoodDto[]> | null = null;

/** API mode only: human-in-the-loop steps after the photo was uploaded. */
export const mealFlow = {
  /** Supported food catalogue (names only; nutrient values stay on the server). */
  foods(): Promise<FoodDto[]> {
    foodsCache ??= http<FoodDto[]>('/foods').then((list) => {
      registerCatalogue(list.map((f) => ({
        id: f.id, code: f.code, nameEn: f.name_en, nameRw: f.name_rw, group: f.category?.code ?? '', servingGrams: f.standard_serving_g,
      })));
      return list;
    }).catch((err) => { foodsCache = null; throw err; });
    return foodsCache;
  },
  detail(id: string, lang: Lang): Promise<MealDetailDto> {
    return http<MealDetailDto>(`/meals/${id}?lang=${lang}`);
  },
  /** Confirm foods → enter portions → calculate. Returns the completed meal. */
  async complete(mealId: string, input: ConfirmInput, lang: Lang): Promise<MealDetailDto> {
    const body = {
      confirmed_foods: input.foodIds.map((food_id) => ({ food_id })),
      unsupported_foods: input.unsupported.map((name) => ({ name })),
    };
    await http(`/meals/${mealId}/${input.alreadyConfirmed ? 'confirmed-foods' : 'confirm'}`, {
      method: input.alreadyConfirmed ? 'PUT' : 'POST', json: body,
    });
    await http(`/meals/${mealId}/portions`, {
      method: 'POST',
      json: { portions: input.portions.map((p) => ({ food_id: p.foodId, quantity: p.quantity, unit: p.unit })) },
    });
    return http<MealDetailDto>(`/meals/${mealId}/nutrition/calculate?lang=${lang}`, { method: 'POST' });
  },
  consentText(): Promise<ConsentTextDto> {
    return http<ConsentTextDto>('/consent/text');
  },
  setConsent(mealId: string, granted: boolean, guardianAttestation: boolean): Promise<ConsentDto> {
    return http<ConsentDto>(`/meals/${mealId}/consent`, {
      method: 'POST', json: { granted, guardian_attestation: guardianAttestation },
    });
  },
  withdrawConsent(mealId: string): Promise<ConsentDto> {
    return http<ConsentDto>(`/meals/${mealId}/consent`, { method: 'DELETE' });
  },
};

/* -------------------------------------------------------------- Analysis */

export interface AnalyzeInput { image: File; previewUrl: string; child: Child; mealType: MealType }

/** Demo mode: an unsaved draft to review. API mode: the meal was created on the server and needs confirmation. */
export type AnalyzeResult = { kind: 'draft'; draft: AnalysisDraft } | { kind: 'meal'; mealId: string; recognition: RecognitionDto };

export const analysisService = {
  async analyze({ image, previewUrl, child, mealType }: AnalyzeInput): Promise<AnalyzeResult> {
    const now = new Date();
    if (!IS_DEMO_MODE) {
      // The food recognition model may run on this device; its scores travel with the photo.
      const { recognizeOnDevice } = await import('../ai/foodRecognition');
      const clientPredictions = await recognizeOnDevice(image);
      const form = new FormData();
      form.append('image', image);
      form.append('child_id', child.id);
      form.append('meal_type', mealType);
      form.append('meal_date', now.toISOString());
      if (clientPredictions) form.append('client_predictions', JSON.stringify(clientPredictions));
      const recognition = await http<RecognitionDto>('/meals/analyze', { method: 'POST', body: form });
      return { kind: 'meal', mealId: recognition.meal_id, recognition };
    }

    // NOT a real AI analysis: picks one of a few fixed demonstration scenarios.
    await delay(2400);
    const childAgeMonths = ageInMonths(child.birthDate, now);
    const pick = (image.size + image.name.length) % DEMO_SCENARIOS.length;
    const foods: RecognizedFood[] = DEMO_SCENARIOS[pick].map(([key, confidence, servings]) => ({ key, confidence, servings }));
    if (foods.length === 0) throw new ApiError('noFood', 422, 'noFood');
    return {
      kind: 'draft',
      draft: {
        childId: child.id, createdAt: now.toISOString(), mealType, imageUrl: previewUrl, foods,
        ...estimate(foods, childAgeMonths), childAgeMonths, source: 'demo',
      },
    };
  },
};
