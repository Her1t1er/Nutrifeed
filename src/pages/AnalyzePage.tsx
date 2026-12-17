import { useEffect, useRef, useState, type DragEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Camera, Upload, ImagePlus, RefreshCw, Trash2, Sparkles, Check, Sun, Maximize, ArrowDownToLine, Plus, FlaskConical,
} from 'lucide-react';
import { PageHeader } from '../components/layout/PageHeader';
import { Button, ButtonLink } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Alert, EmptyState, ErrorState, Skeleton } from '../components/ui/States';
import { Spinner } from '../components/ui/Spinner';
import { CameraCapture } from '../components/CameraCapture';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';
import { analysisService } from '../api/services';
import { ApiError } from '../api/http';
import { IS_DEMO_MODE } from '../api/config';
import { PendingMealsNotice } from '../components/results/PendingMealsNotice';
import { ageInMonths } from '../utils/age';
import { ACCEPTED_TYPES, prefersNativeCamera, prepareImage, type ImageError } from '../utils/image';
import type { TranslationKey } from '../i18n/en';
import type { MealType } from '../types';

const MEAL_TYPES: MealType[] = ['breakfast', 'lunch', 'dinner', 'snack'];
const IMG_ERR: Record<ImageError, TranslationKey> = {
  type: 'analyze.errFileType', size: 'analyze.errFileSize', small: 'analyze.errFileSmall', read: 'analyze.errFileRead',
};
const PROGRESS: TranslationKey[] = ['analyze.progress1', 'analyze.progress2', 'analyze.progress3', 'analyze.progress4'];

function defaultMealType(): MealType {
  const h = new Date().getHours();
  if (h < 10) return 'breakfast';
  if (h < 15) return 'lunch';
  if (h < 17) return 'snack';
  return 'dinner';
}

export function AnalyzePage() {
  const { t, formatAge } = useI18n();
  const { status, children, reload, setDraft, pendingMeals } = useData();
  const navigate = useNavigate();
  const [params] = useSearchParams();

  const [childId, setChildId] = useState<string>(params.get('child') ?? '');
  const [mealType, setMealType] = useState<MealType>(defaultMealType);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string>('');
  const [imageError, setImageError] = useState('');
  const [preparing, setPreparing] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [errors, setErrors] = useState<{ child?: string; photo?: string }>({});
  const [phase, setPhase] = useState<'idle' | 'analyzing' | 'error'>('idle');
  const [analysisError, setAnalysisError] = useState('');
  const [progress, setProgress] = useState(0);

  const uploadRef = useRef<HTMLInputElement>(null);
  const captureRef = useRef<HTMLInputElement>(null);

  // Auto-select when there is only one child.
  useEffect(() => {
    if (!childId && children.length === 1) setChildId(children[0].id);
  }, [children, childId]);

  // Start downloading the on-device food recognition model while the parent chooses a photo.
  useEffect(() => {
    if (IS_DEMO_MODE) return;
    void import('../ai/foodRecognition').then((m) => m.warmUpFoodModel()).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (phase !== 'analyzing') return;
    setProgress(0);
    const id = setInterval(() => setProgress((p) => Math.min(p + 1, PROGRESS.length - 1)), 650);
    return () => clearInterval(id);
  }, [phase]);

  const acceptFile = async (f: File | undefined | null) => {
    if (!f) return;
    setImageError('');
    setErrors((e) => ({ ...e, photo: undefined }));
    setPreparing(true);
    const res = await prepareImage(f);
    setPreparing(false);
    if (!res.ok) { setImageError(t(IMG_ERR[res.error])); return; }
    setFile(f);
    setPreview(res.dataUrl);
  };

  const removePhoto = () => {
    setFile(null);
    setPreview('');
    setImageError('');
    if (uploadRef.current) uploadRef.current.value = '';
    if (captureRef.current) captureRef.current.value = '';
  };

  const openCamera = () => {
    if (prefersNativeCamera()) captureRef.current?.click();
    else setCameraOpen(true);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    void acceptFile(e.dataTransfer.files?.[0]);
  };

  const analyze = async () => {
    const e = {
      child: !childId ? t('analyze.errChild') : undefined,
      photo: !file ? t('analyze.errPhoto') : undefined,
    };
    setErrors(e);
    if (e.child || e.photo) {
      document.getElementById(e.child ? 'step-child' : 'step-photo')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    const child = children.find((c) => c.id === childId)!;
    setPhase('analyzing');
    setAnalysisError('');
    try {
      const result = await analysisService.analyze({ image: file!, previewUrl: preview, child, mealType });
      if (result.kind === 'draft') {
        setDraft(result.draft);
        navigate('/app/analyze/result');
      } else {
        // API mode: the meal now exists on the server; the next screen asks the user to confirm the foods.
        void reload();
        navigate(`/app/meals/${result.mealId}`);
      }
    } catch (err) {
      setAnalysisError(
        err instanceof ApiError && err.code === 'noFood' ? t('analyze.errNoFood')
          : err instanceof ApiError && err.code === 'network' ? t('error.network')
            : err instanceof ApiError && err.status && err.status < 500 && err.message ? `${t('analyze.errFailed')} ${err.message}`
              : t('error.generic'),
      );
      setPhase('error');
    }
  };

  const selectedChild = children.find((c) => c.id === childId);
  const step1Done = !!selectedChild;
  const step2Done = !!file;

  if (phase === 'analyzing') {
    return (
      <div className="page page-narrow">
        <Card className="analyzing-card" aria-live="polite">
          <div className="analyzing-photo">
            <img src={preview} alt={t('analyze.previewAlt')} />
            <div className="scan-line" aria-hidden />
          </div>
          <h1 className="analyzing-title"><Spinner size={26} /> {t('analyze.analyzing')}</h1>
          <ol className="progress-steps">
            {PROGRESS.map((k, i) => (
              <li key={k} className={i < progress ? 'done' : i === progress ? 'current' : ''}>
                <span className="progress-dot" aria-hidden>{i < progress ? <Check size={14} /> : i + 1}</span>
                {t(k)}
              </li>
            ))}
          </ol>
          {IS_DEMO_MODE && <Alert kind="warning" icon={<FlaskConical size={18} />}>{t('analyze.demoNote')}</Alert>}
        </Card>
      </div>
    );
  }

  return (
    <div className="page page-narrow">
      <PageHeader title={t('analyze.title')} subtitle={t('analyze.subtitle')} />
      {pendingMeals.length > 0 && <PendingMealsNotice />}

      <ol className="stepper" aria-label="Steps">
        {[t('analyze.step1'), t('analyze.step2'), t('analyze.step3')].map((label, i) => {
          const done = i === 0 ? step1Done : i === 1 ? step2Done : false;
          const current = !done && (i === 0 || (i === 1 && step1Done) || (i === 2 && step1Done && step2Done));
          return (
            <li key={label} className={`${done ? 'done' : ''} ${current ? 'current' : ''}`} aria-current={current ? 'step' : undefined}>
              <span className="stepper-dot" aria-hidden>{done ? <Check size={16} /> : i + 1}</span>
              <span className="stepper-label">{label}</span>
            </li>
          );
        })}
      </ol>

      {phase === 'error' && (
        <ErrorState title={t('analyze.errFailed')} body={analysisError} onRetry={analyze} retryLabel={t('common.retry')} />
      )}

      {/* Step 1 — child */}
      <Card id="step-child" className={`step-section ${errors.child ? 'has-error' : ''}`}>
        <h2 className="step-title"><span className="step-badge">1</span>{t('analyze.whichChild')}</h2>
        {status === 'loading' || status === 'idle' ? (
          <div className="child-pick-grid">{[0, 1, 2].map((i) => <Skeleton key={i} height={76} radius={14} />)}</div>
        ) : status === 'error' ? (
          <ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} />
        ) : children.length === 0 ? (
          <EmptyState title={t('analyze.noChildren')} action={<ButtonLink to="/app/children?new=1&return=analyze" icon={<Plus size={18} aria-hidden />}>{t('analyze.addChild')}</ButtonLink>} />
        ) : (
          <div className="child-pick-grid" role="radiogroup" aria-label={t('analyze.whichChild')}>
            {children.map((c) => (
              <label key={c.id} className={`child-pick ${childId === c.id ? 'selected' : ''}`}>
                <input type="radio" name="child" value={c.id} checked={childId === c.id}
                  onChange={() => { setChildId(c.id); setErrors((e) => ({ ...e, child: undefined })); }} />
                <span className={`avatar avatar-${c.gender ?? 'none'}`} aria-hidden>{c.name[0]}</span>
                <span className="child-pick-text">
                  <strong>{c.name}</strong>
                  <span>{formatAge(ageInMonths(c.birthDate))}</span>
                </span>
                <span className="child-pick-check" aria-hidden><Check size={16} /></span>
              </label>
            ))}
            <Link to="/app/children?new=1&return=analyze" className="child-pick child-pick-add">
              <Plus size={20} aria-hidden /> {t('analyze.addChild')}
            </Link>
          </div>
        )}
        {errors.child && <p className="field-error" role="alert">{errors.child}</p>}

        {children.length > 0 && (
          <fieldset className="meal-type">
            <legend className="field-label">{t('analyze.mealType')}</legend>
            <div className="segmented">
              {MEAL_TYPES.map((m) => (
                <label key={m} className={mealType === m ? 'active' : ''}>
                  <input type="radio" name="mealType" value={m} checked={mealType === m} onChange={() => setMealType(m)} />
                  {t(`meal.${m}`)}
                </label>
              ))}
            </div>
          </fieldset>
        )}
      </Card>

      {/* Step 2 — photo */}
      <Card id="step-photo" className={`step-section ${errors.photo || imageError ? 'has-error' : ''}`}>
        <h2 className="step-title"><span className="step-badge">2</span>{t('analyze.step2')}</h2>

        <input ref={uploadRef} type="file" accept={ACCEPTED_TYPES.join(',')} hidden onChange={(e) => void acceptFile(e.target.files?.[0])} />
        <input ref={captureRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => void acceptFile(e.target.files?.[0])} />

        {preview ? (
          <div className="photo-preview">
            <img src={preview} alt={t('analyze.previewAlt')} />
            <div className="photo-preview-actions">
              <Button variant="secondary" icon={<RefreshCw size={18} aria-hidden />} onClick={() => uploadRef.current?.click()}>{t('analyze.replace')}</Button>
              <Button variant="ghost" icon={<Trash2 size={18} aria-hidden />} onClick={removePhoto}>{t('analyze.remove')}</Button>
            </div>
          </div>
        ) : (
          <div
            className={`dropzone ${dragOver ? 'drag' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
          >
            {preparing ? <Spinner size={36} label={t('common.loading')} /> : <>
              <span className="dropzone-icon" aria-hidden><ImagePlus size={36} /></span>
              <div className="dropzone-buttons">
                <Button size="lg" icon={<Camera size={22} aria-hidden />} onClick={openCamera}>{t('analyze.takePhoto')}</Button>
                <Button size="lg" variant="secondary" icon={<Upload size={22} aria-hidden />} onClick={() => uploadRef.current?.click()}>{t('analyze.upload')}</Button>
              </div>
              <p className="dropzone-hint hide-touch">{t('analyze.dropHere')}</p>
              <p className="dropzone-hint">{t('analyze.fileHint')}</p>
            </>}
          </div>
        )}
        {(imageError || errors.photo) && <p className="field-error" role="alert">{imageError || errors.photo}</p>}

        {!preview && (
          <div className="photo-tips">
            <strong>{t('analyze.tipsTitle')}</strong>
            <ul>
              <li><ArrowDownToLine size={18} aria-hidden />{t('analyze.tip1')}</li>
              <li><Sun size={18} aria-hidden />{t('analyze.tip2')}</li>
              <li><Maximize size={18} aria-hidden />{t('analyze.tip3')}</li>
            </ul>
          </div>
        )}
      </Card>

      {/* Step 3 — analyze */}
      <Card className="step-section">
        <h2 className="step-title"><span className="step-badge">3</span>{t('analyze.step3')}</h2>
        {IS_DEMO_MODE && <Alert kind="warning" icon={<FlaskConical size={18} />}>{t('analyze.demoNote')}</Alert>}
        <Button size="lg" block icon={<Sparkles size={22} aria-hidden />} onClick={analyze} disabled={preparing}>
          {t('analyze.button')}
        </Button>
      </Card>

      <CameraCapture open={cameraOpen} onClose={() => setCameraOpen(false)} onCapture={(f) => void acceptFile(f)} />
    </div>
  );
}
