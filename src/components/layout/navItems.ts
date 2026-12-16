import { Apple, BarChart3, Camera, History, LayoutDashboard, UserCog, Users, type LucideIcon } from 'lucide-react';
import type { TranslationKey } from '../../i18n/en';

export interface NavItem { to: string; label: TranslationKey; short: TranslationKey; icon: LucideIcon; end?: boolean }

export const NAV_ITEMS: NavItem[] = [
  { to: '/app', label: 'nav.dashboard', short: 'nav.dashboard', icon: LayoutDashboard, end: true },
  { to: '/app/analyze', label: 'nav.analyze', short: 'nav.analyzeShort', icon: Camera },
  { to: '/app/history', label: 'nav.history', short: 'nav.historyShort', icon: History },
  { to: '/app/children', label: 'nav.children', short: 'nav.children', icon: Users },
  { to: '/app/reports', label: 'nav.reports', short: 'nav.reports', icon: BarChart3 },
];

export const ADMIN_NAV_ITEMS: NavItem[] = [
  { to: '/admin', label: 'admin.nav.overview', short: 'admin.nav.overview', icon: LayoutDashboard, end: true },
  { to: '/admin/users', label: 'admin.nav.users', short: 'admin.nav.users', icon: UserCog },
  { to: '/admin/foods', label: 'admin.nav.foods', short: 'admin.nav.foodsShort', icon: Apple },
];
