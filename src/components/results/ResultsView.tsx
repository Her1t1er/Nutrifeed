import { useState, type ReactNode } from 'react';
import {
  Apple, Beef, Wheat, Check, X, Plus, Trash2, Lightbulb, FlaskConical, Info, Flame, AlertTriangle, CalendarDays, Utensils,
  ThumbsUp, ListChecks,
} from 'lucide-react';
import { Card, CardHeader } from '../ui/Card';
import { Badge, CATEGORY_ICONS } from '../ui/Badges';
import { Meter } from '../ui/Meter';
import { Alert } from '../ui/States';
import { Button } from '../ui/Button';
import { MealThumb } from '../ui/MealThumb';
import { FoodIllustration } from '../food/FoodIllustration';
import { useI18n } from '../../i18n/I18nContext';
import { FOOD_KEYS, foodInfo } from '../../data/foods';
import { groupCoverage, mealTargets } from '../../utils/nutrition';
import type { AnalysisDraft, Child, FoodKey, MealAnalysis, RecognizedFood } from '../../types';
import { en, type TranslationKey } from '../../i18n/en';

const LOW_CONFIDENCE = 0.65;

interface Props {
  meal: MealAnalysis | AnalysisDraft;
  child?: Child;
  editable?: boolean;
  onFoodsChange?: (foods: RecognizedFood[]) => void;
  actions: ReactNode;
  statusBadge?: ReactNode;
}

export function ResultsView({ meal, child, editable, onFoodsChange, actions, statusBadge }: Props) {
  const { t, formatAge, formatDate, formatNumber, lang } = useI18n();
  const targets = mealTargets(meal.childAgeMonths);
  const missing = new Set(meal.missingNutrients ?? []);
  const kcalPct = Math.round((meal.totals.kcal / targets.kcal) * 100);
  const insights = meal.insights;
  const coverage = groupCoverage(meal.foods);
  const CatIcon = CATEGORY_ICONS[meal.category];
  const [addKey, setAddKey] = useState<FoodKey | ''>('');

  const available = FOOD_KEYS.filter((k) => !meal.foods.some((f) => f.key === k));
  const removeFood = (key: FoodKey) => onFoodsChange?.(meal.foods.filter((f) => f.key !== key));
  const addFood = () => {
    if (!addKey) return;
    onFoodsChange?.([...meal.foods, { key: addKey, confidence: null, servings: 1 }]);
    setAddKey('');
  };

  // Energy split from macronutrients (4/4/9 kcal per g).
  const pE = meal.totals.protein * 4, cE = meal.totals.carbs * 4, fE = meal.totals.fat * 9;
  const totE = pE + cE + fE || 1;
  const macros = [
    { key: 'protein' as const, grams: meal.totals.protein, pct: Math.round((pE / totE) * 100), cls: 'm-protein', Icon: Beef },
    { key: 'carbs' as const, grams: meal.totals.carbs, pct: Math.round((cE / totE) * 100), cls: 'm-carbs', Icon: Wheat },
    { key: 'fat' as const, grams: meal.totals.fat, pct: Math.round((fE / totE) * 100), cls: 'm-fat', Icon: Apple },
  ];
  const micros: { key: 'iron' | 'vitaminA' | 'vitaminC' | 'calcium' | 'zinc'; unit: string }[] = [
    { key: 'iron', unit: 'mg' }, { key: 'vitaminA', unit: 'µg' }, { key: 'vitaminC', unit: 'mg' }, { key: 'calcium', unit: 'mg' }, { key: 'zinc', unit: 'mg' },
  ];

  return (
    <div className="results">
      {meal.source === 'demo' && (
        <div className="demo-ribbon" role="note"><FlaskConical size={20} aria-hidden /><span>{t('results.demoLabel')}</span></div>
      )}
      {insights?.isMock && (
        <div className="demo-ribbon" role="note"><FlaskConical size={20} aria-hidden /><span>{t('results.mockLabel')}</span></div>
      )}

      {/* Summary */}
      <Card className={`result-summary cat-bg-${meal.category}`}>
        <MealThumb meal={meal} size={148} alt={t('results.photoAlt')} />
        <div className="result-summary-body">
          <div className="result-summary-meta">
            {child && <span><strong>{child.name}</strong> · {formatAge(meal.childAgeMonths)}</span>}
            <span><Utensils size={16} aria-hidden /> {t(`meal.${meal.mealType}`)}</span>
            <span><CalendarDays size={16} aria-hidden /> {formatDate(meal.createdAt, true)}</span>
            {statusBadge}
          </div>
          <p className="result-summary-label">{t('results.rating')}</p>
          <div className="result-rating">
            <CatIcon size={40} aria-hidden className={`cat-icon-${meal.category}`} />
            <div>
              <p className="result-rating-title">{t(`category.${meal.category}`)}</p>
              <p className="result-rating-desc">{insights?.explanation ?? t(`category.${meal.category}.desc` as TranslationKey)}</p>
            </div>
          </div>
          <CategoryScale value={meal.category} />
        </div>
      </Card>

      <div className="results-grid">
        {/* Recognised foods */}
        <Card className="results-foods">
          <CardHeader title={t('results.recognized')} subtitle={t('results.recognizedCount', { n: meal.foods.length })} />
          {meal.foods.length === 0 ? <Alert kind="warning">{t('results.noFoods')}</Alert> : (
            <ul className="food-cards">
              {meal.foods.map((f) => {
                const info = foodInfo(f.key);
                const low = f.confidence !== null && f.confidence < LOW_CONFIDENCE;
                const conf = f.confidence !== null ? Math.round(f.confidence * 100) : 0;
                return (
                  <li key={f.key} className={`food-card ${low ? 'low' : ''}`}>
                    <FoodIllustration food={f.key} size={64} />
                    <div className="food-card-body">
                      <strong className="food-name">{info.localName}</strong>
                      {lang === 'en' && <span className="food-en">{info.englishName}</span>}
                      <span className="food-portion">
                        {f.grams === undefined
                          ? <>{t('results.portion', { n: formatNumber(f.servings, 1) })} · ~{Math.round(info.servingGrams * f.servings)} g</>
                          : f.grams === null ? t('results.portionUnknown') : t('results.portionGrams', { g: formatNumber(f.grams) })}
                      </span>
                      {f.confidence === null ? (
                        <Badge tone="orange">{t('results.addedByYou')}</Badge>
                      ) : (
                        <div className="confidence">
                          <span className="confidence-label">{t('results.confidence')}: <strong>{conf}%</strong></span>
                          <Meter value={conf} tone={low ? 'orange' : 'green'} label={`${t('results.confidence')} ${conf}%`} />
                          {low && <span className="confidence-low"><AlertTriangle size={14} aria-hidden /> {t('results.confidenceLow')}</span>}
                        </div>
                      )}
                    </div>
                    {editable && (
                      <button className="icon-btn food-remove" onClick={() => removeFood(f.key)} aria-label={t('results.removeFood', { food: info.localName })}>
                        <Trash2 size={18} />
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {insights && insights.unsupportedFoods.length > 0 && (
            <Alert kind="warning" icon={<AlertTriangle size={18} />}>{t('results.unsupported', { foods: insights.unsupportedFoods.join(', ') })}</Alert>
          )}
          {editable && (
            <div className="food-edit">
              <p className="muted"><Info size={16} aria-hidden /> {t('results.editHint')}</p>
              <div className="food-add">
                <label htmlFor="add-food" className="sr-only">{t('results.addFood')}</label>
                <select id="add-food" className="input" value={addKey} onChange={(e) => setAddKey(e.target.value as FoodKey)}>
                  <option value="">{t('results.addFoodSelect')}</option>
                  {available.map((k) => <option key={k} value={k}>{foodInfo(k).localName}{lang === 'en' ? ` — ${foodInfo(k).englishName}` : ''}</option>)}
                </select>
                <Button variant="secondary" icon={<Plus size={18} aria-hidden />} onClick={addFood} disabled={!addKey}>{t('results.addFoodButton')}</Button>
              </div>
            </div>
          )}
        </Card>

        {/* Nutrition */}
        <Card className="results-nutrition">
          <CardHeader title={t('results.nutrition')} />
          <div className="kcal-hero">
            <span className="kcal-icon" aria-hidden><Flame size={28} /></span>
            <div>
              {missing.has('kcal') ? <p className="kcal-value">{t('results.notAvailable')}</p> : <>
                <p className="kcal-value">{formatNumber(meal.totals.kcal)} <span>kcal</span></p>
                <p className="muted">{t('results.kcalOfTarget', { p: kcalPct })}</p>
              </>}
            </div>
          </div>

          <h3 className="sub-title">{t('results.macros')}</h3>
          <div className="macro-bar" aria-hidden>
            {macros.map((m) => m.pct > 0 && <span key={m.key} className={m.cls} style={{ width: `${m.pct}%` }} />)}
          </div>
          <ul className="macro-list">
            {macros.map(({ key, grams, pct, cls, Icon }) => (
              <li key={key}>
                <span className={`macro-swatch ${cls}`} aria-hidden><Icon size={14} /></span>
                <span className="macro-name">{t(`nutrient.${key}`)}</span>
                {missing.has(key) ? <strong>{t('results.notAvailable')}</strong> : <>
                  <strong>{formatNumber(grams, 1)} g</strong>
                  <span className="muted">{pct}% kcal</span>
                </>}
              </li>
            ))}
          </ul>

          <h3 className="sub-title">{t('results.micros')}</h3>
          <ul className="micro-list">
            {micros.map(({ key, unit }) => {
              if (missing.has(key)) {
                return (
                  <li key={key}>
                    <div className="micro-row"><span>{t(`nutrient.${key}`)}</span><strong>{t('results.notAvailable')}</strong></div>
                    <Meter value={0} tone="gray" label={t('results.notAvailable')} />
                  </li>
                );
              }
              const pct = Math.round((meal.totals[key] / targets[key]) * 100);
              const tone = pct >= 80 ? 'green' : pct >= 40 ? 'orange' : 'red';
              return (
                <li key={key}>
                  <div className="micro-row">
                    <span>{t(`nutrient.${key}`)}</span>
                    <strong>{formatNumber(meal.totals[key], 1)} {unit}</strong>
                  </div>
                  <Meter value={Math.min(pct, 100)} tone={tone} label={t('results.ofNeed', { p: pct })} />
                  <span className="micro-pct">{t('results.ofNeed', { p: pct })}</span>
                </li>
              );
            })}
          </ul>
        </Card>

        {/* Groups */}
        <Card className="results-groups">
          <CardHeader title={t('results.groups')} />
          <ul className="group-list">
            {([
              ['staple', coverage.staple],
              ['protein', coverage.protein],
              ['vegetablesFruit', coverage.vegetablesFruit],
            ] as const).map(([g, ok]) => (
              <li key={g} className={ok ? 'ok' : 'missing'}>
                <span className="group-icon" aria-hidden>{ok ? <Check size={18} /> : <X size={18} />}</span>
                <div>
                  <strong>{t(`group.${g}`)}</strong>
                  <span className="muted">{t(`group.${g}.hint` as TranslationKey)}</span>
                </div>
                <span className="group-state">{ok ? t('results.present') : t('results.missing')}</span>
              </li>
            ))}
          </ul>
        </Card>

        {/* Recommendations */}
        <Card className="results-recs">
          <CardHeader title={t('results.recommendations')} icon={<Lightbulb size={20} aria-hidden />} />
          <ul className="rec-list">
            {meal.recommendations.map((r) => (
              <li key={r.key} className={`rec rec-${r.priority}`}>
                <span className="rec-icon" aria-hidden><Lightbulb size={18} /></span>
                <div>
                  {`rec.${r.key}.title` in en || !r.title ? <>
                    <strong>{t(`rec.${r.key}.title` as TranslationKey)}</strong>
                    <p>{t(`rec.${r.key}.body` as TranslationKey)}</p>
                  </> : <>
                    <strong>{r.title}</strong>
                    <p>{r.body}</p>
                  </>}
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {insights && (insights.strengths.length > 0 || insights.gaps.length > 0 || insights.limitations.length > 0) && (
        <Card className="results-insights">
          {insights.strengths.length > 0 && <>
            <h3 className="sub-title"><ThumbsUp size={18} aria-hidden /> {t('results.strengths')}</h3>
            <ul className="insight-list">{insights.strengths.map((x) => <li key={x}>{x}</li>)}</ul>
          </>}
          {insights.gaps.length > 0 && <>
            <h3 className="sub-title"><ListChecks size={18} aria-hidden /> {t('results.gaps')}</h3>
            <ul className="insight-list">{insights.gaps.map((x) => <li key={x}>{x}</li>)}</ul>
          </>}
          {insights.limitations.length > 0 && <>
            <h3 className="sub-title"><AlertTriangle size={18} aria-hidden /> {t('results.limitations')}</h3>
            <ul className="insight-list">{insights.limitations.map((x) => <li key={x}>{x}</li>)}</ul>
          </>}
        </Card>
      )}

      <Alert kind="info" icon={<Info size={18} />}>{meal.source === 'api' ? t('results.serverEstimateNote') : t('results.estimateNote')}</Alert>

      <div className="results-actions">{actions}</div>
    </div>
  );
}

/** Three-step scale so the rating reads as a position, not only a colour. */
function CategoryScale({ value }: { value: MealAnalysis['category'] }) {
  const order = ['limited', 'needs_improvement', 'balanced'] as const;
  const { t } = useI18n();
  return (
    <div className="cat-scale" aria-hidden>
      {order.map((c) => (
        <div key={c} className={`cat-scale-seg cat-seg-${c} ${c === value ? 'active' : ''}`}>
          <span />
          <small>{t(`category.${c}`)}</small>
        </div>
      ))}
    </div>
  );
}
