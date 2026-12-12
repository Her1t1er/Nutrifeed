import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { en, type TranslationKey } from './en';
import { rw } from './rw';
import type { Lang } from '../types';

const DICTS: Record<Lang, Record<TranslationKey, string>> = { en, rw };
const LANG_KEY = 'nutrifeed.lang';
const RW_MONTHS = ['Mutarama', 'Gashyantare', 'Werurwe', 'Mata', 'Gicurasi', 'Kamena', 'Nyakanga', 'Kanama', 'Nzeri', 'Ukwakira', 'Ugushyingo', 'Ukuboza'];

type Params = Record<string, string | number>;

interface I18nValue {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: TranslationKey, params?: Params) => string;
  formatDate: (iso: string, withTime?: boolean) => string;
  formatShortDate: (iso: string) => string;
  formatAge: (months: number) => string;
  formatNumber: (n: number, digits?: number) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (saved === 'en' || saved === 'rw') return saved;
  } catch { /* ignore */ }
  return navigator.language?.toLowerCase().startsWith('rw') ? 'rw' : 'en';
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);

  useEffect(() => {
    document.documentElement.lang = lang === 'rw' ? 'rw' : 'en';
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try { localStorage.setItem(LANG_KEY, l); } catch { /* ignore */ }
  }, []);

  const value = useMemo<I18nValue>(() => {
    const t = (key: TranslationKey, params?: Params) => {
      let s = DICTS[lang][key] ?? en[key] ?? key;
      if (params) for (const [k, v] of Object.entries(params)) s = s.split(`{${k}}`).join(String(v));
      return s;
    };
    const pad = (n: number) => String(n).padStart(2, '0');
    const formatDate = (iso: string, withTime = false) => {
      const d = new Date(iso);
      if (lang === 'rw') {
        const base = `${d.getDate()} ${RW_MONTHS[d.getMonth()]} ${d.getFullYear()}`;
        return withTime ? `${base}, ${pad(d.getHours())}:${pad(d.getMinutes())}` : base;
      }
      return d.toLocaleDateString('en-GB', {
        day: 'numeric', month: 'short', year: 'numeric',
        ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
      });
    };
    const formatShortDate = (iso: string) => {
      const d = new Date(iso);
      if (lang === 'rw') return `${d.getDate()} ${RW_MONTHS[d.getMonth()].slice(0, 3)}.`;
      return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
    };
    const formatAge = (months: number) => {
      const y = Math.floor(months / 12);
      const m = months % 12;
      if (y === 0) return t('common.ageMonths', { m });
      const out = m === 0 ? t('common.ageYears', { y }) : t('common.age', { y, m });
      // English singular: "1 yr", not "1 yrs".
      return lang === 'en' && y === 1 ? out.replace('yrs', 'yr') : out;
    };
    const formatNumber = (n: number, digits = 0) =>
      n.toLocaleString('en-GB', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
    return { lang, setLang, t, formatDate, formatShortDate, formatAge, formatNumber };
  }, [lang, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error('useI18n must be used inside I18nProvider');
  return ctx;
}
