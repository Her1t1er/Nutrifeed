import {
  createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode,
} from 'react';
import { childService, mealService, type ChildInput } from '../api/services';
import type { AnalysisDraft, Child, MealAnalysis } from '../types';
import { useAuth } from './AuthContext';

type Status = 'idle' | 'loading' | 'ready' | 'error';

interface DataValue {
  status: Status;
  children: Child[];
  meals: MealAnalysis[];
  reload: () => Promise<void>;
  createChild: (i: ChildInput) => Promise<Child>;
  updateChild: (id: string, i: ChildInput) => Promise<Child>;
  removeChild: (id: string) => Promise<void>;
  saveMeal: (d: AnalysisDraft) => Promise<{ meal: MealAnalysis; imageDropped: boolean }>;
  removeMeal: (id: string) => Promise<void>;
  childById: (id: string) => Child | undefined;
  /** The latest unsaved analysis (kept in memory between the analyze and results pages). */
  draft: AnalysisDraft | null;
  setDraft: (d: AnalysisDraft | null) => void;
}

const DataContext = createContext<DataValue | null>(null);

export function DataProvider({ children: node }: { children: ReactNode }) {
  const { user } = useAuth();
  const [status, setStatus] = useState<Status>('idle');
  const [children, setChildren] = useState<Child[]>([]);
  const [meals, setMeals] = useState<MealAnalysis[]>([]);
  const [draft, setDraft] = useState<AnalysisDraft | null>(null);

  const reload = useCallback(async () => {
    setStatus('loading');
    try {
      const [c, m] = await Promise.all([childService.list(), mealService.list()]);
      setChildren(c);
      setMeals(m);
      setStatus('ready');
    } catch {
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    if (user) void reload();
    else { setChildren([]); setMeals([]); setDraft(null); setStatus('idle'); }
  }, [user, reload]);

  const createChild = useCallback(async (i: ChildInput) => {
    const c = await childService.create(i);
    setChildren((prev) => [...prev, c]);
    return c;
  }, []);
  const updateChild = useCallback(async (id: string, i: ChildInput) => {
    const c = await childService.update(id, i);
    setChildren((prev) => prev.map((x) => (x.id === id ? c : x)));
    return c;
  }, []);
  const removeChild = useCallback(async (id: string) => {
    await childService.remove(id);
    setChildren((prev) => prev.filter((x) => x.id !== id));
    setMeals((prev) => prev.filter((m) => m.childId !== id));
  }, []);
  const saveMeal = useCallback(async (d: AnalysisDraft) => {
    const res = await mealService.save(d);
    setMeals((prev) => [res.meal, ...prev]);
    return res;
  }, []);
  const removeMeal = useCallback(async (id: string) => {
    await mealService.remove(id);
    setMeals((prev) => prev.filter((m) => m.id !== id));
  }, []);
  const childById = useCallback((id: string) => children.find((c) => c.id === id), [children]);

  const value = useMemo<DataValue>(() => ({
    status, children, meals, reload, createChild, updateChild, removeChild, saveMeal, removeMeal, childById, draft, setDraft,
  }), [status, children, meals, reload, createChild, updateChild, removeChild, saveMeal, removeMeal, childById, draft]);

  return <DataContext.Provider value={value}>{node}</DataContext.Provider>;
}

export function useData() {
  const ctx = useContext(DataContext);
  if (!ctx) throw new Error('useData must be used inside DataProvider');
  return ctx;
}
