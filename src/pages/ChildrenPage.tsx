import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Plus, Pencil, Trash2, Camera, History, Baby, StickyNote } from 'lucide-react';
import { PageHeader } from '../components/layout/PageHeader';
import { Button, ButtonLink } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Field } from '../components/ui/Field';
import { Modal, ConfirmDialog } from '../components/ui/Modal';
import { EmptyState, ErrorState, Skeleton, Alert } from '../components/ui/States';
import { CategoryBadge } from '../components/ui/Badges';
import { useI18n } from '../i18n/I18nContext';
import { useData } from '../context/DataContext';
import { useToast } from '../context/ToastContext';
import { ageInMonths } from '../utils/age';
import { hasErrors } from '../utils/validation';
import type { Child, Gender } from '../types';
import type { ChildInput } from '../api/services';

interface FormState { name: string; birthDate: string; gender: Gender | ''; notes: string }
const EMPTY: FormState = { name: '', birthDate: '', gender: '', notes: '' };
const todayIso = () => new Date().toISOString().slice(0, 10);

export function ChildrenPage() {
  const { t, formatAge, formatDate } = useI18n();
  const { status, children, meals, reload, createChild, updateChild, removeChild } = useData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();

  const [editing, setEditing] = useState<Child | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [toDelete, setToDelete] = useState<Child | null>(null);
  const [deleting, setDeleting] = useState(false);

  const returnTo = params.get('return');

  useEffect(() => {
    if (params.get('new') === '1') openNew();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function openNew() {
    setEditing(null); setForm(EMPTY); setErrors({}); setFormError(''); setFormOpen(true);
  }
  function openEdit(c: Child) {
    setEditing(c);
    setForm({ name: c.name, birthDate: c.birthDate, gender: c.gender ?? '', notes: c.notes ?? '' });
    setErrors({}); setFormError(''); setFormOpen(true);
  }
  function closeForm() {
    setFormOpen(false);
    if (params.get('new')) { params.delete('new'); setParams(params, { replace: true }); }
  }

  const set = <K extends keyof FormState>(k: K, v: FormState[K]) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (ev: FormEvent) => {
    ev.preventDefault();
    setFormError('');
    const bd = form.birthDate ? new Date(form.birthDate) : null;
    const e = {
      name: !form.name.trim() ? t('error.required') : form.name.trim().length < 2 ? t('error.nameShort') : undefined,
      birthDate: !bd || isNaN(bd.getTime()) ? t('error.required')
        : form.birthDate > todayIso() ? t('children.errBirthFuture')
          : ageInMonths(form.birthDate) >= 18 * 12 ? t('children.errBirthOld') : undefined,
    };
    setErrors(e);
    if (hasErrors(e)) return;
    const input: ChildInput = {
      name: form.name.trim(), birthDate: form.birthDate, gender: form.gender || undefined, notes: form.notes.trim() || undefined,
    };
    setSaving(true);
    try {
      const saved = editing ? await updateChild(editing.id, input) : await createChild(input);
      notify(t('children.saved'));
      setFormOpen(false);
      if (!editing && returnTo === 'analyze') navigate(`/app/analyze?child=${saved.id}`, { replace: true });
      else if (params.get('new')) { params.delete('new'); setParams(params, { replace: true }); }
    } catch {
      setFormError(t('error.generic'));
    } finally {
      setSaving(false);
    }
  };

  const confirmDelete = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await removeChild(toDelete.id);
      notify(t('children.deleted'));
      setToDelete(null);
    } catch {
      notify(t('error.generic'), 'error');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="page">
      <PageHeader title={t('children.title')} subtitle={t('children.subtitle')}
        actions={<Button size="lg" icon={<Plus size={22} aria-hidden />} onClick={openNew}>{t('children.add')}</Button>} />

      {status === 'error' ? (
        <ErrorState title={t('error.generic')} onRetry={reload} retryLabel={t('common.retry')} />
      ) : status !== 'ready' ? (
        <div className="child-grid">{[0, 1, 2].map((i) => <Skeleton key={i} height={210} radius={20} />)}</div>
      ) : children.length === 0 ? (
        <Card><EmptyState icon={<Baby size={28} />} title={t('children.emptyTitle')} body={t('children.emptyBody')}
          action={<Button icon={<Plus size={18} aria-hidden />} onClick={openNew}>{t('children.add')}</Button>} /></Card>
      ) : (
        <ul className="child-grid">
          {children.map((c) => {
            const cm = meals.filter((m) => m.childId === c.id);
            const last = cm[0];
            return (
              <li key={c.id} className="card child-card">
                <div className="child-card-head">
                  <span className={`avatar avatar-lg avatar-${c.gender ?? 'none'}`} aria-hidden>{c.name[0]}</span>
                  <div className="child-card-title">
                    <h2>{c.name}</h2>
                    <p className="muted">
                      {formatAge(ageInMonths(c.birthDate))}
                      {c.gender && <> · {t(c.gender === 'female' ? 'children.girl' : 'children.boy')}</>}
                    </p>
                  </div>
                  <div className="child-card-tools">
                    <button className="icon-btn" onClick={() => openEdit(c)} aria-label={`${t('common.edit')} – ${c.name}`}><Pencil size={18} /></button>
                    <button className="icon-btn icon-btn-danger" onClick={() => setToDelete(c)} aria-label={`${t('common.delete')} – ${c.name}`}><Trash2 size={18} /></button>
                  </div>
                </div>
                {c.notes && <p className="child-notes"><StickyNote size={16} aria-hidden /> {c.notes}</p>}
                <div className="child-card-stats">
                  <span>{t('children.meals', { n: cm.length })}</span>
                  {last ? <>
                    <span className="muted">{formatDate(last.createdAt)}</span>
                    <CategoryBadge category={last.category} size="sm" />
                  </> : <span className="muted">{t('dash.noMealsYet')}</span>}
                </div>
                <div className="child-card-actions">
                  <ButtonLink to={`/app/analyze?child=${c.id}`} icon={<Camera size={18} aria-hidden />}>{t('children.analyzeFor')}</ButtonLink>
                  <ButtonLink to={`/app/history?child=${c.id}`} variant="secondary" icon={<History size={18} aria-hidden />}>{t('children.viewMeals')}</ButtonLink>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <Modal open={formOpen} onClose={closeForm} title={editing ? t('children.edit') : t('children.add')} closeLabel={t('common.close')}
        footer={<>
          <Button variant="ghost" onClick={closeForm}>{t('common.cancel')}</Button>
          <Button type="submit" form="child-form" loading={saving}>{saving ? t('common.saving') : t('children.saveChild')}</Button>
        </>}>
        <form id="child-form" onSubmit={submit} noValidate className="form-stack">
          {formError && <Alert kind="error">{formError}</Alert>}
          <Field label={t('children.name')} hint={t('children.nameHint')} error={errors.name}>
            <input className="input" value={form.name} onChange={(e) => set('name', e.target.value)} maxLength={60} />
          </Field>
          <Field label={t('children.birthDate')} hint={t('children.birthDateHint')} error={errors.birthDate}>
            <input className="input" type="date" max={todayIso()} value={form.birthDate} onChange={(e) => set('birthDate', e.target.value)} />
          </Field>
          <fieldset className="field">
            <legend className="field-label">{t('children.gender')} <span className="field-optional">({t('common.optional')})</span></legend>
            <div className="segmented">
              {([['female', t('children.girl')], ['male', t('children.boy')], ['', t('children.genderNone')]] as const).map(([v, label]) => (
                <label key={v || 'none'} className={form.gender === v ? 'active' : ''}>
                  <input type="radio" name="gender" value={v} checked={form.gender === v} onChange={() => set('gender', v)} />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
          <Field label={t('children.notes')} optionalLabel={t('common.optional')}>
            <textarea className="input" rows={2} placeholder={t('children.notesPlaceholder')} value={form.notes} onChange={(e) => set('notes', e.target.value)} maxLength={200} />
          </Field>
        </form>
      </Modal>

      <ConfirmDialog open={!!toDelete} title={t('common.delete')} message={toDelete ? t('children.confirmDelete', { name: toDelete.name }) : ''}
        confirmLabel={t('common.delete')} cancelLabel={t('common.cancel')} loading={deleting}
        onConfirm={confirmDelete} onCancel={() => setToDelete(null)} />
    </div>
  );
}
