import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Calculator, FlaskConical, Info, Plus, Sparkles, Trash2, Check } from 'lucide-react';
import { Card, CardHeader } from '../ui/Card';
import { Alert, ErrorState } from '../ui/States';
import { Button } from '../ui/Button';
import { Meter } from '../ui/Meter';
import { Spinner } from '../ui/Spinner';
import { MealThumb } from '../ui/MealThumb';
import { FoodIllustration } from '../food/FoodIllustration';
import { useI18n } from '../../i18n/I18nContext';
import { mealFlow } from '../../api/services';
import { ApiError, resolveApiUrl } from '../../api/http';
import type { FoodDto, MealDetailDto, PortionUnit } from '../../api/backend';

interface Row { foodId: string; code: string; nameEn: string; nameRw: string | null; quantity: string; unit: PortionUnit }

/** Units the user can type directly. Household measures need a measure picker and are left out here. */
const UNITS: PortionUnit[] = ['serving', 'g', 'ml'];

function unitsFor(food: FoodDto | undefined): PortionUnit[] {
  const allowed = food?.portion_units ?? ['g'];
  return UNITS.filter((u) => allowed.includes(u));
}

/**
 * Human-in-the-loop step (API mode): the AI only *suggests* foods. The user chooses the foods that were really
 * eaten and enters each portion; only then does the backend calculate nutrients.
 */
export function ConfirmFoods({ detail, childName, onCompleted }: {
  detail: MealDetailDto; childName: string; onCompleted: (d: MealDetailDto) => void;
}) {
  const { t, lang } = useI18n();
  const [catalogue, setCatalogue] = useState<FoodDto[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [rows, setRows] = useState<Row[]>(() => detail.confirmed_foods.map((f) => ({
    foodId: f.food_id, code: f.food_code, nameEn: f.name_en, nameRw: f.name_rw,
    quantity: f.portion ? String(f.portion.quantity) : '', unit: f.portion?.unit ?? 'serving',
  })));
  const [unsupported, setUnsupported] = useState<string[]>(() => detail.unsupported_foods.map((u) => u.name));
  const [addId, setAddId] = useState('');
  const [otherName, setOtherName] = useState('');
  const [rowErrors, setRowErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  const loadFoods = () => {
    setLoadError(false);
    mealFlow.foods().then(setCatalogue).catch(() => setLoadError(true));
  };
  useEffect(loadFoods, []);

  const byId = useMemo(() => new Map((catalogue ?? []).map((f) => [f.id, f])), [catalogue]);
  const name = (r: { nameRw: string | null; nameEn: string }) => (lang === 'rw' ? r.nameRw || r.nameEn : r.nameEn);

  const addFood = (food: FoodDto) => {
    if (rows.some((r) => r.foodId === food.id)) return;
    const units = unitsFor(food);
    // The amount is left empty on purpose: portions are never guessed.
    setRows((prev) => [...prev, {
      foodId: food.id, code: food.code, nameEn: food.name_en, nameRw: food.name_rw, quantity: '', unit: units[0] ?? 'g',
    }]);
    setFormError('');
  };
  const updateRow = (id: string, patch: Partial<Row>) => {
    setRows((prev) => prev.map((r) => (r.foodId === id ? { ...r, ...patch } : r)));
    setRowErrors((prev) => ({ ...prev, [id]: '' }));
  };
  const addUnsupported = () => {
    const v = otherName.trim();
    if (v && !unsupported.includes(v) && unsupported.length < 10) setUnsupported([...unsupported, v.slice(0, 80)]);
    setOtherName('');
  };

  const suggestions = [...detail.predictions].sort((a, b) => a.rank - b.rank).filter((p) => p.food_id);

  const submit = async (ev: FormEvent) => {
    ev.preventDefault();
    setFormError('');
    if (rows.length === 0) { setFormError(t('confirm.errNoFoods')); return; }
    const errs: Record<string, string> = {};
    for (const r of rows) {
      const q = Number(r.quantity.replace(',', '.'));
      if (!r.quantity.trim() || !Number.isFinite(q) || q <= 0 || q > 5000) errs[r.foodId] = t('confirm.errQuantity');
    }
    setRowErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      const result = await mealFlow.complete(detail.id, {
        foodIds: rows.map((r) => r.foodId),
        unsupported,
        portions: rows.map((r) => ({ foodId: r.foodId, quantity: Number(r.quantity.replace(',', '.')), unit: r.unit })),
        alreadyConfirmed: detail.confirmed,
      }, lang);
      onCompleted(result);
    } catch (err) {
      setFormError(err instanceof ApiError && err.code === 'network' ? t('error.network')
        : err instanceof ApiError && err.message ? err.message : t('error.generic'));
      setSaving(false);
    }
  };

  const meal = { imageUrl: resolveApiUrl(detail.image_url), foods: rows.map((r) => ({ key: r.code, confidence: null, servings: 1 })) };

  return (
    <form className="confirm" onSubmit={submit} noValidate>
      {detail.is_mock && (
        <div className="demo-ribbon" role="note"><FlaskConical size={20} aria-hidden /><span>{t('confirm.mock')}</span></div>
      )}

      <Card className="confirm-photo">
        <MealThumb meal={meal} size={120} alt={t('results.photoAlt')} />
        <div>
          <h2>{t('confirm.title')}</h2>
          <p className="muted">{t('confirm.subtitle', { name: childName })}</p>
        </div>
      </Card>

      <Card>
        <CardHeader title={t('confirm.suggestions')} icon={<Sparkles size={20} aria-hidden />} subtitle={suggestions.length ? t('confirm.suggestionsHint') : undefined} />
        {detail.recognition_status === 'unavailable' ? <Alert kind="info" icon={<Info size={18} />}>{t('confirm.unavailable')}</Alert>
          : suggestions.length === 0 ? <Alert kind="info" icon={<Info size={18} />}>{t('confirm.noSuggestions')}</Alert> : (
            <ul className="suggestions">
              {suggestions.map((p) => {
                const added = rows.some((r) => r.foodId === p.food_id);
                const conf = Math.round(p.confidence * 100);
                const food = byId.get(p.food_id!);
                return (
                  <li key={p.rank}>
                    <button type="button" className="suggestion" disabled={added || !food} aria-pressed={added}
                      onClick={() => food && addFood(food)}>
                      <FoodIllustration food={p.food_code ?? ''} size={44} />
                      <span className="suggestion-body">
                        <strong>{lang === 'rw' ? p.food_name_rw || p.food_name : p.food_name_en || p.food_name}</strong>
                        <small>{t('results.confidence')}: {conf}%</small>
                        <Meter value={conf} tone={conf >= 65 ? 'green' : 'orange'} label={`${t('results.confidence')} ${conf}%`} />
                      </span>
                      {added ? <Check size={18} aria-label={t('confirm.added')} /> : <Plus size={18} aria-label={t('confirm.add')} />}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
      </Card>

      <Card>
        <CardHeader title={t('confirm.selected')} />
        {rows.length === 0 ? <p className="muted">{t('confirm.noneSelected')}</p> : (
          <ul className="portion-rows">
            {rows.map((r) => {
              const food = byId.get(r.foodId);
              const units = unitsFor(food);
              const err = rowErrors[r.foodId];
              const qid = `qty-${r.foodId}`;
              return (
                <li key={r.foodId} className="portion-row">
                  <FoodIllustration food={r.code} size={48} />
                  <span className="portion-row-name">
                    <strong>{name(r)}</strong>
                    {food?.standard_serving_g && r.unit === 'serving' && <small className="muted">{t('confirm.servingHint', { g: food.standard_serving_g })}</small>}
                  </span>
                  <button type="button" className="icon-btn" onClick={() => setRows(rows.filter((x) => x.foodId !== r.foodId))}
                    aria-label={t('confirm.remove', { food: name(r) })}><Trash2 size={18} /></button>
                  <div className="portion-inputs">
                    <label htmlFor={qid}>{t('confirm.quantity')}</label>
                    <input id={qid} className="input" type="text" inputMode="decimal" value={r.quantity} aria-invalid={err ? true : undefined}
                      aria-describedby={err ? `${qid}-err` : undefined} onChange={(e) => updateRow(r.foodId, { quantity: e.target.value })} />
                    <select className="input" value={r.unit} aria-label={t('confirm.quantity')}
                      onChange={(e) => updateRow(r.foodId, { unit: e.target.value as PortionUnit })}>
                      {(units.length ? units : [r.unit]).map((u) => <option key={u} value={u}>{t(`confirm.unit.${u}` as 'confirm.unit.g')}</option>)}
                    </select>
                    {err && <span id={`${qid}-err`} className="field-error">{err}</span>}
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        <h3 className="sub-title">{t('confirm.addOther')}</h3>
        {loadError ? <ErrorState title={t('confirm.loadFoodsFailed')} onRetry={loadFoods} retryLabel={t('common.retry')} />
          : !catalogue ? <Spinner size={22} /> : (
            <div className="food-add">
              <label htmlFor="confirm-add" className="sr-only">{t('confirm.addOther')}</label>
              <select id="confirm-add" className="input" value={addId} onChange={(e) => setAddId(e.target.value)}>
                <option value="">{t('results.addFoodSelect')}</option>
                {catalogue.filter((f) => !rows.some((r) => r.foodId === f.id)).map((f) => (
                  <option key={f.id} value={f.id}>{f.name_rw || f.name_en}{lang === 'en' && f.name_rw ? ` — ${f.name_en}` : ''}</option>
                ))}
              </select>
              <Button variant="secondary" icon={<Plus size={18} aria-hidden />} disabled={!addId}
                onClick={() => { const f = byId.get(addId); if (f) addFood(f); setAddId(''); }}>{t('results.addFoodButton')}</Button>
            </div>
          )}

        <h3 className="sub-title">{t('confirm.notListed')}</h3>
        <p className="muted">{t('confirm.notListedHint')}</p>
        <div className="food-add">
          <label htmlFor="confirm-other" className="sr-only">{t('confirm.notListedPlaceholder')}</label>
          <input id="confirm-other" className="input" maxLength={80} placeholder={t('confirm.notListedPlaceholder')} value={otherName}
            onChange={(e) => setOtherName(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addUnsupported(); } }} />
          <Button variant="secondary" icon={<Plus size={18} aria-hidden />} onClick={addUnsupported} disabled={!otherName.trim()}>{t('results.addFoodButton')}</Button>
        </div>
        {unsupported.length > 0 && (
          <ul className="tag-list">
            {unsupported.map((u) => (
              <li key={u}>{u}
                <button type="button" className="icon-btn" onClick={() => setUnsupported(unsupported.filter((x) => x !== u))}
                  aria-label={t('confirm.remove', { food: u })}><Trash2 size={14} /></button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {formError && <Alert kind="error">{formError}</Alert>}
      <div className="results-actions">
        <Button type="submit" size="lg" icon={<Calculator size={20} aria-hidden />} loading={saving}>
          {saving ? t('confirm.submitting') : t('confirm.submit')}
        </Button>
      </div>
    </form>
  );
}
