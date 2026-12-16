/**
 * Administrator endpoints (API mode only: administrator accounts exist only on the server).
 * Administrators see aggregated platform statistics, never individual children's records or photos.
 */
import { http } from './http';
import type { FoodDto, Page } from './backend';
import type { AccountRole } from '../types';

export interface PlatformSummary {
  users_by_role: Record<AccountRole, number>;
  registered_users: number;
  child_profiles: number;
  meal_analyses: number;
  meals_by_status: Record<string, number>;
  most_confirmed_foods: { code: string; name_en: string; count: number }[];
  category_distribution: Record<string, number>;
  recognition_corrections: {
    meals_with_ai_suggestions: number;
    top1_confirmed?: number;
    other_suggestion_confirmed?: number;
    no_suggestion_confirmed?: number;
    top1_acceptance_rate: number | null;
  };
  training_consents: Record<'granted' | 'declined' | 'withdrawn', number>;
  training_examples: Record<string, number>;
  dataset_growth: { version: string; status: string; created_at: string; examples: number | null }[];
  model_performance: {
    model_version_id: string; version: string; status: string; is_active: boolean;
    live_predictions: number; live_top1_acceptance_rate: number | null;
  }[];
}

export interface ActiveModelStatus {
  available: boolean;
  is_mock: boolean;
  model_version: string | null;
  message: string | null;
}

export interface AdminUser {
  id: string;
  full_name: string;
  email: string;
  role: AccountRole;
  preferred_language: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  deactivated_at: string | null;
}

export const adminService = {
  summary: () => http<PlatformSummary>('/reports/summary'),
  activeModel: () => http<ActiveModelStatus>('/admin/models/active'),
  users: (opts: { role?: AccountRole; limit: number; offset: number }) => {
    const q = new URLSearchParams({ limit: String(opts.limit), offset: String(opts.offset) });
    if (opts.role) q.set('role', opts.role);
    return http<Page<AdminUser>>(`/admin/users?${q}`);
  },
  setActive: (id: string, active: boolean) =>
    http<AdminUser>(`/admin/users/${id}/${active ? 'activate' : 'deactivate'}`, { method: 'POST' }),
  /** Every catalogue food, including ones that are currently unavailable. */
  foods: () => http<AdminFood[]>('/admin/foods'),
};

export interface AdminFood extends Omit<FoodDto, 'category'> {
  is_available: boolean;
  category: { code: string; name_en: string; name_rw: string | null; diversity_group: string } | null;
}
